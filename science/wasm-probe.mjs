import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [packageModule, packageCache] = process.argv.slice(2);
assert.ok(packageModule && packageCache, "Informe pyodide.mjs e o diretório descartável das wheels.");
const { loadPyodide, version } = await import(pathToFileURL(resolve(packageModule)));
assert.equal(version, "314.0.8");
const start = process.cpuUsage();
const boot = await loadPyodide({ packageCacheDir: resolve(packageCache) });
await boot.loadPackage(["numpy", "scipy", "scikit-learn"], { messageCallback: console.error });
const loadCpuMs = totalMs(process.cpuUsage(start));

for (const path of ["pca.py", "demo.py", "test_pca.py", "fixtures/bancada-v1.json"]) {
  const contents = await readFile(new URL(path, import.meta.url), "utf8");
  boot.FS.mkdirTree(path.startsWith("fixtures/") ? "/science/fixtures" : "/science");
  boot.FS.writeFile("/science/" + path, contents);
}

const versions = JSON.parse(boot.runPython(`
import json, scipy, sklearn, sys
sys.path.insert(0, "/")
import numpy as np
from science.pca import fit
json.dumps(dict(python=sys.version.split()[0], numpy=np.__version__,
                scipy=scipy.__version__, sklearn=sklearn.__version__))
`));

function totalMs(duration) {
  return (duration.user + duration.system) / 1000;
}

const measurements = [];
for (const [rows, columns] of [[12, 5], [40, 30], [175, 401], [316, 316], [100, 1000]]) {
  boot.runPython(`
x = np.random.default_rng(20261207).normal(size=(${rows}, ${columns}))
ids = list(range(x.shape[1]))
`);
  const cpuMs = [];
  for (let attempt = 0; attempt < 5; attempt++) {
    const begin = process.cpuUsage();
    boot.runPython("result = fit(x, 2, ids)\nNone");
    cpuMs.push(totalMs(process.cpuUsage(begin)));
  }
  measurements.push({ rows, columns, cells: rows * columns, cpuMs, peakRssKiB: process.resourceUsage().maxRSS });
}

const parity = boot.runPython(`
import unittest
suite = unittest.defaultTestLoader.loadTestsFromName('science.test_pca')
run = unittest.TextTestRunner(stream=sys.stderr).run(suite)
run.wasSuccessful()
`);
assert.equal(parity, true, "Paridade científica WASM divergente.");
console.log(JSON.stringify({ version, versions, loadCpuMs, measurements, parity }, null, 2));
