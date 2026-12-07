import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";

const root = new URL("../", import.meta.url);
const read = (path) => readFile(new URL(path, root), "utf8");
const contract = await read("contracts/demo-v1.openapi.json");
const { paths } = JSON.parse(contract);
const path = Object.keys(paths).find((key) => paths[key].get?.operationId === "getDemo");
if (!path?.startsWith("/api/v1/")) throw new Error("Operação getDemo v1 indisponível.");

const contractSha256 = createHash("sha256").update(contract).digest("hex");
const fixture = JSON.parse(await read("science/fixtures/bancada-v1.json"));
const router = await read("api/router.mjs");
const dist = new URL("dist/", root);
await mkdir(dist, { recursive: true });
await writeFile(new URL("worker.mjs", dist),
  router + `\nexport default demoWorker(${JSON.stringify(path)}, ${JSON.stringify({ contractSha256, ...fixture })});\n`);
