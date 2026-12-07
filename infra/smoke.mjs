import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { resolve, join } from "node:path";
import { pathToFileURL } from "node:url";
import { setTimeout } from "node:timers/promises";
import { assetFiles, verify, workerName, targets } from "./release.mjs";

const [target, endpoint, folder = ".release"] = process.argv.slice(2);
assert.ok(targets.includes(target));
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

const request = (address, options) =>
  fetch(address, { ...options, redirect: "error", signal: AbortSignal.timeout(8000) });

async function smoke() {
  for (const asset of assetFiles.filter((file) => file !== "_headers")) {
    const response = await request(new URL(asset === "index.html" ? "/" : `/${asset}`, url));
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
