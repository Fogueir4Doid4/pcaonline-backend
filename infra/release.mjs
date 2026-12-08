import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { copyFile, lstat, mkdir, readFile, readdir, writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const backend = fileURLToPath(new URL("../", import.meta.url));
export const targets = ["local", "staging", "production"];
export const assetFiles = [
  "_headers", "app.mjs", "client.mjs", "contract.mjs", "guia.html", "guide.css", "guide.mjs",
  "guide/curves.mjs", "guide/en.mjs", "guide/es.mjs", "guide/plot.mjs", "guide/pt.mjs",
  "i18n.mjs", "index.html", "messages.mjs", "style.css",
].sort();
const payloadFiles = [
  "code/worker.mjs", ...assetFiles.map((name) => `public/${name}`),
  ...targets.map((target) => `wrangler-${target}.json`),
].sort();
const sha = (bytes) => createHash("sha256").update(bytes).digest("hex");
const commit = /^[a-f0-9]{40}$/;
const name = (target) => ({ local: "pcaonline-local", staging: "pcaonline-staging", production: "pcaonline" })[target];
export const workerName = name;

function config(target) {
  return {
    name: name(target),
    main: "./code/worker.mjs",
    base_dir: "./code",
    compatibility_date: "2026-11-12",
    no_bundle: true,
    workers_dev: target !== "local",
    preview_urls: false,
    assets: { directory: "./public", run_worker_first: ["/api", "/api/*"] },
  };
}

async function allFiles(root, relative = "") {
  const files = [];
  for (const entry of await readdir(join(root, relative), { withFileTypes: true })) {
    const path = (relative ? relative + "/" : "") + entry.name;
    if (entry.isDirectory()) files.push(...await allFiles(root, path));
    else if (entry.isFile()) files.push(path);
    else throw new Error(`Tipo de arquivo proibido na release: ${path}`);
  }
  return files.sort();
}

async function regular(path) {
  assert.ok((await lstat(path)).isFile(), `Esperado arquivo regular: ${path}`);
  return readFile(path);
}

export async function verify(folder, expectedBackend, expectedFrontend) {
  assert.deepEqual(await allFiles(folder), [...payloadFiles, "manifest.json"].sort());
  const manifest = JSON.parse(await readFile(join(folder, "manifest.json"), "utf8"));
  assert.deepEqual(Object.keys(manifest).sort(), ["backend", "contractSha256", "files", "frontend", "schema"]);
  assert.equal(manifest.schema, 1);
  assert.match(manifest.backend, commit);
  assert.match(manifest.frontend, commit);
  if (expectedBackend) assert.equal(manifest.backend, expectedBackend);
  if (expectedFrontend) assert.equal(manifest.frontend, expectedFrontend);
  assert.deepEqual(Object.keys(manifest.files).sort(), payloadFiles);
  for (const file of payloadFiles) {
    const contents = await regular(join(folder, file));
    assert.equal(sha(contents), manifest.files[file], `SHA-256 divergente: ${file}`);
    assert.doesNotMatch(contents.toString("utf8"),
      /-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:ghp_|github_pat_|AKIA)[A-Za-z0-9_]{16,}|(?:CLOUDFLARE_API_TOKEN|PASSWORD)\s*=|Test_data\/|dados_bezafibrato_pls|\.pkl\b/i,
      `Conteúdo restrito: ${file}`);
  }
  for (const target of targets) {
    assert.deepEqual(JSON.parse(await readFile(join(folder, `wrangler-${target}.json`))), config(target));
  }
  const contract = await readFile(join(backend, "contracts/demo-v1.openapi.json"));
  assert.equal(manifest.contractSha256, sha(contract));
  // O módulo estático exporta exatamente a rota e o digest contratados.
  const { paths } = JSON.parse(contract);
  const path = Object.keys(paths).find((route) => paths[route].get?.operationId === "getDemo");
  assert.equal(await readFile(join(folder, "public/contract.mjs"), "utf8"),
    `export const demoPath = ${JSON.stringify(path)};\nexport const contractSha256 = "${manifest.contractSha256}";\n`);
  const fixture = JSON.parse(await readFile(join(backend, "science/fixtures/bancada-v1.json")));
  const router = await readFile(join(backend, "api/router.mjs"), "utf8");
  assert.equal(await readFile(join(folder, "code/worker.mjs"), "utf8"),
    router + `\nexport default demoWorker(${JSON.stringify(path)}, ${JSON.stringify({ contractSha256: manifest.contractSha256, ...fixture })});\n`);
  return manifest;
}

async function pack(frontend, folder, backendSha, frontendSha) {
  assert.match(backendSha ?? "", commit, "Informe o SHA completo do backend.");
  assert.match(frontendSha ?? "", commit, "Informe o SHA completo do frontend.");
  const assets = join(frontend, "dist");
  assert.deepEqual(await allFiles(assets), assetFiles);
  const canonical = await readFile(join(backend, "contracts/demo-v1.openapi.json"));
  assert.deepEqual(await regular(join(frontend, "contracts/demo-v1.openapi.json")), canonical,
    "O snapshot do frontend diverge do OpenAPI canônico.");
  await mkdir(folder);
  await mkdir(join(folder, "public"));
  await mkdir(join(folder, "code"));
  await copyFile(join(backend, "dist/worker.mjs"), join(folder, "code/worker.mjs"));
  for (const file of assetFiles) {
    const output = join(folder, "public", file);
    await mkdir(dirname(output), { recursive: true });
    await copyFile(join(assets, file), output);
  }
  for (const target of targets) {
    await writeFile(join(folder, `wrangler-${target}.json`), JSON.stringify(config(target), null, 2) + "\n");
  }
  const files = {};
  for (const file of payloadFiles) files[file] = sha(await regular(join(folder, file)));
  const manifest = { schema: 1, backend: backendSha, frontend: frontendSha, contractSha256: sha(canonical), files };
  await writeFile(join(folder, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
  return verify(folder, backendSha, frontendSha);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [command, ...args] = process.argv.slice(2);
  if (command === "pack" && args.length === 4) console.log(await pack(...args));
  else if (command === "verify" && [1, 3].includes(args.length)) console.log(await verify(...args));
  else throw new Error("Uso: release.mjs pack FRONTEND_DIR DESTINO BACKEND_SHA FRONTEND_SHA | verify DESTINO [BACKEND_SHA FRONTEND_SHA]");
}
