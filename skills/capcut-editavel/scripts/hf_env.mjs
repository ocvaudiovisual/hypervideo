// Acha, sem instalar nada novo, o que o próprio HyperFrames já baixou: puppeteer-core, Chrome headless e GSAP.
// Funciona no Mac, Windows e Linux. Sobrescreva com HF_CHROME=<binário do chrome> e HF_NODE_MODULES=<pasta node_modules>.
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { execSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

function npxDirs() {
  const dirs = [];
  if (process.env.HF_NODE_MODULES) dirs.push(path.dirname(process.env.HF_NODE_MODULES));
  try { dirs.push(path.join(execSync("npm config get cache", { encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], shell: true }).trim(), "_npx")); } catch {}
  dirs.push(path.join(os.homedir(), ".npm", "_npx"));
  if (process.env.LOCALAPPDATA) dirs.push(path.join(process.env.LOCALAPPDATA, "npm-cache", "_npx"));
  return [...new Set(dirs)].filter(d => fs.existsSync(d));
}

// procura <base>/<qualquer>/<rel> (pastas de hash do npx), a mais recente primeiro
function findIn(rel) {
  if (process.env.HF_NODE_MODULES) { const p = path.join(process.env.HF_NODE_MODULES, rel.replace(/^node_modules[\\/]/, "")); if (fs.existsSync(p)) return p; }
  const hits = [];
  for (const base of npxDirs()) for (const d of fs.readdirSync(base)) {
    const p = path.join(base, d, rel); if (fs.existsSync(p)) hits.push(p);
  }
  return hits.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)[0];
}

export function puppeteer() {
  const pkg = findIn(path.join("node_modules", "puppeteer-core", "package.json"));
  if (!pkg) throw new Error("puppeteer-core não encontrado — rode uma vez: npx hyperframes --version");
  return createRequire(pkg)("puppeteer-core");
}

export function chromeBin() {
  if (process.env.HF_CHROME) return process.env.HF_CHROME;
  const root = path.join(os.homedir(), ".cache", "hyperframes", "chrome");
  const names = new Set(["chrome-headless-shell", "chrome-headless-shell.exe", "chrome", "chrome.exe"]);
  const found = [];
  const walk = (d, depth) => {
    if (depth > 5 || !fs.existsSync(d)) return;
    for (const e of fs.readdirSync(d, { withFileTypes: true })) {
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p, depth + 1);
      else if (names.has(e.name)) found.push(p);
    }
  };
  walk(root, 0);
  // prefere o headless-shell e a versão mais nova
  found.sort((a, b) => (b.includes("headless-shell") - a.includes("headless-shell")) || b.localeCompare(a, undefined, { numeric: true }));
  if (!found.length) throw new Error("Chrome do HyperFrames não encontrado em " + root + " — rode uma vez: npx hyperframes render (ou defina HF_CHROME)");
  return found[0];
}

export function gsapPath() {
  for (const v of ["3.15.0", "3.14.2"]) {
    const p = findIn(path.join("node_modules", "hyperframes", "dist", "vendor", "npm", `gsap@${v}`, "dist", "gsap.min.js"));
    if (p) return p;
  }
  const p = findIn(path.join("node_modules", "gsap", "dist", "gsap.min.js"));
  if (p) return p;
  throw new Error("gsap.min.js não encontrado no pacote hyperframes — rode uma vez: npx hyperframes --version");
}

// CLI: node hf_env.mjs  -> imprime o que achou (usado pelo check.py)
if (process.argv[1] && fs.realpathSync(path.resolve(process.argv[1])) === fs.realpathSync(fileURLToPath(import.meta.url))) {
  const out = {};
  for (const [k, f] of Object.entries({ puppeteer: () => findIn(path.join("node_modules", "puppeteer-core", "package.json")), chrome: chromeBin, gsap: gsapPath })) {
    try { out[k] = f() || null; } catch (e) { out[k] = null; out[k + "_erro"] = e.message; }
  }
  console.log(JSON.stringify(out));
}
