import { access, readFile, readdir } from "node:fs/promises";
import { dirname, extname, relative, resolve } from "node:path";

const root = resolve(process.argv[2] ?? ".");
const ignored = new Set(["dist", "node_modules", "Test_data", "calibracao-pls-beza", "dados", "__pycache__"]);
let checked = 0;
const broken = [];

async function check(source, ref) {
  if (/^(?:[a-z][a-z0-9+.-]*:|\/\/|#)/i.test(ref)) return;
  const path = ref.split("#", 1)[0];
  checked++;
  try {
    await access(resolve(dirname(source), decodeURIComponent(path)));
  } catch {
    broken.push(`${relative(root, source)} → ${ref}`);
  }
}

async function walk(dir) {
  for (const item of await readdir(dir, { withFileTypes: true })) {
    if (item.name.startsWith(".") && item.name !== ".github" || ignored.has(item.name)) continue;
    const file = resolve(dir, item.name);
    if (item.isDirectory()) await walk(file);
    if (!item.isFile()) continue;
    if (extname(file) === ".md") {
      const markdown = (await readFile(file, "utf8")).replace(/^```[^\n]*\n[\s\S]*?^```.*$/gm, "");
      for (const match of markdown.matchAll(/\]\(<?([^\s)>]+)>?\)/g)) await check(file, match[1]);
    }
    if (item.name === "doc-paths.json") {
      for (const ref of JSON.parse(await readFile(file, "utf8"))) await check(file, ref);
    }
  }
}
await walk(root);
if (broken.length) throw new Error(`Referências locais ausentes:\n${broken.join("\n")}`);
console.log(`${checked} referências locais conferidas.`);
