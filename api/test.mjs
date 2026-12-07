import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import test from "node:test";
import Ajv from "ajv/dist/2020.js";
import worker from "../dist/worker.mjs";

const source = await readFile(new URL("../contracts/demo-v1.openapi.json", import.meta.url));
const { components, paths } = JSON.parse(source);
const demo = Object.keys(paths).find((path) => paths[path].get?.operationId === "getDemo");
const origin = "https://demo.invalid";
const ajv = new Ajv();
const validate = (status) => {
  const { $ref } = paths[demo].get.responses[status].content["application/json"].schema;
  const pointer = /^#\/components\/schemas\/(\w+)$/.exec($ref);
  assert.ok(pointer, "Schema de resposta precisa referenciar o OpenAPI.");
  return ajv.compile(components.schemas[pointer[1]]);
};

test("resposta real do Worker valida no OpenAPI e identifica os bytes do contrato", async () => {
  const response = await worker.fetch(new Request(origin + demo));
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("cache-control"), "no-store");
  const report = await response.json();
  const schema = validate(200);
  assert.ok(schema(report), JSON.stringify(schema.errors));
  assert.equal(report.contractSha256, createHash("sha256").update(source).digest("hex"));
  assert.equal(new Set(report.samples.map(({ id }) => id)).size, report.dataset.rows);
});

test("somente a rota GET da prova está disponível", async () => {
  const method = await worker.fetch(new Request(origin + demo, { method: "POST", body: "{}" }));
  assert.equal(method.status, 405);
  assert.equal(method.headers.get("allow"), "GET");
  assert.ok(validate(405)(await method.json()));
  for (const path of ["/api", "/api/v1/projects", "/api/v1/demo/other", "/api/v2/demo"]) {
    const missing = await worker.fetch(new Request(origin + path));
    assert.equal(missing.status, 404);
    assert.deepEqual(await missing.json(), { code: "not_found" });
  }
});
