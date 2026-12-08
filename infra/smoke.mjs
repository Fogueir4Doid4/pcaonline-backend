import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import { setTimeout } from "node:timers/promises";
import { assetFiles, verify, workerName, targets } from "./release.mjs";

const [target, endpoint, folder = ".release", mode] = process.argv.slice(2);
assert.ok(targets.includes(target));
assert.ok(mode === undefined || (target === "staging" && mode === "--access-only"));
const url = new URL(endpoint);
assert.equal(url.href, url.origin + "/");
assert.equal(url.protocol, target === "local" ? "http:" : "https:");
if (target === "local") assert.equal(url.hostname, "127.0.0.1");
else assert.match(url.hostname, new RegExp(`^${workerName(target)}\\.[a-z0-9-]+\\.workers\\.dev$`));

const manifest = await verify(folder);
const mod = (path) => import(pathToFileURL(resolve(join(folder, path))));
const { getDemo } = await mod("public/client.mjs");
const { demoPath } = await mod("public/contract.mjs");
const { default: worker } = await mod("code/worker.mjs");

const accessHeaders = new Headers();
if (target === "staging") {
  for (const [header, variable] of [
    ["CF-Access-Client-Id", "PCAONLINE_ACCESS_CLIENT_ID"],
    ["CF-Access-Client-Secret", "PCAONLINE_ACCESS_CLIENT_SECRET"],
  ]) {
    const value = process.env[variable];
    assert.ok(value && /^[A-Za-z0-9._-]+$/.test(value),
      `Defina o secret ${variable} do Cloudflare Access no ambiente de staging.`);
    accessHeaders.set(header, value);
  }
}

function request(address, options) {
  assert.equal(new URL(address).origin, url.origin);
  const headers = new Headers(options?.headers);
  for (const [header, value] of accessHeaders) headers.set(header, value);
  return fetch(address, { ...options, headers, redirect: "error", signal: AbortSignal.timeout(8000) });
}

async function assertProtected(path) {
  const response = await fetch(new URL(path, url), { redirect: "manual", signal: AbortSignal.timeout(8000) });
  try {
    if (response.status === 401 || response.status === 403) return;
    const location = response.headers.get("location");
    assert.ok([302, 303, 307, 308].includes(response.status) && location,
      `Staging deve exigir autenticação em ${path} (HTTP ${response.status}).`);
    const signIn = new URL(location, url);
    assert.equal(signIn.protocol, "https:");
    assert.match(signIn.pathname, /^\/cdn-cgi\/access\/login(?:\/|$)/,
      `Redirecionamento inesperado sem credenciais em ${path}.`);
  } finally {
    await response.body?.cancel();
  }
}

async function smoke() {
  if (mode === "--access-only") {
    await assertProtected("/");
    const response = await request(url);
    await response.body?.cancel();
    assert.equal(response.status, 200, "O token de serviço deve abrir a raiz do Worker de staging existente.");
    console.log("Staging: acesso anônimo bloqueado e token de serviço aceito.");
    return;
  }
  if (target === "staging") {
    for (const path of ["/", "/guia", demoPath]) await assertProtected(path);
  }
  for (const asset of assetFiles.filter((file) => file !== "_headers")) {
    const path = asset === "index.html" ? "/" : `/${asset.replace(/\.html$/, "")}`;
    const response = await request(new URL(path, url));
    assert.equal(response.status, 200, asset);
    const body = Buffer.from(await response.arrayBuffer());
    assert.equal(createHash("sha256").update(body).digest("hex"), manifest.files[`public/${asset}`], asset);
    assert.match(response.headers.get("content-type") ?? "",
      asset.endsWith(".mjs") ? /javascript/i : asset.endsWith(".css") ? /text\/css/i : /text\/html/i);
    assert.equal(response.headers.get("x-content-type-options"), "nosniff");
  }
  const expected = await worker.fetch(new Request(new URL(demoPath, url)));
  assert.deepEqual(await getDemo(url, request), await expected.json());
  const unsupported = await request(new URL(demoPath, url), { method: "POST" });
  assert.equal(unsupported.status, 405);
  assert.equal((await request(new URL("/api/v1/projects", url))).status, 404);
  console.log(`Smoke ${target}: assets, cliente, API sintética, erros e SHA-256 conferidos.`);
}

for (let attempt = 1; ; attempt++) {
  try {
    await smoke();
    break;
  } catch (error) {
    if (attempt === 6) throw error;
    await setTimeout(2000);
  }
}
