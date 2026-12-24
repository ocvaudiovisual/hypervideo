// Acha, sem instalar nada novo, o que o próprio HyperFrames já baixou: puppeteer-core, Chrome headless e GSAP.
// Funciona no Mac, Windows e Linux. Sobrescreva com HF_CHROME=<binário do chrome> e HF_NODE_MODULES=<pasta node_modules>.
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { execSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath, pathToFileURL } from "node:url";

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

// ------------------------------------------------------------------ páginas de medição (extract_text.mjs e conferir_tela.mjs)
export const fontFaces = manifest => Object.entries(manifest).flatMap(([fam, ws]) => Object.entries(ws).map(([w, f]) =>
  `@font-face{font-family:${JSON.stringify(fam)};font-weight:${w};src:url("${pathToFileURL(f).href}")}`)).join("\n");

// blocos de texto dentro de um elemento: junta os trechos em linha (span, b...) no bloco que os contém
export const UNITS_JS = `window.__textUnits = root => {
  const hasDirectText = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const isInline = el => ["SPAN", "B", "STRONG", "I", "EM", "BR", "SUP", "SUB"].includes(el.tagName);
  const set = [];
  for (const el of root.querySelectorAll("*")) {
    if (el.closest("svg, script, style, template") || !hasDirectText(el)) continue;
    let u = el;
    while (u.parentElement && u.parentElement !== root) {
      const p = u.parentElement;
      if (hasDirectText(p) || [...p.children].every(isInline)) u = p; else break;
    }
    if (!set.includes(u)) set.push(u);
  }
  return set;
};`;

// página só com uma composição (compositions/<id>.html), no tamanho do quadro
export function compHtml(proj, id, fontCss, gsapJs, VW, VH) {
  const src = fs.readFileSync(path.join(proj, "compositions", id + ".html"), "utf8");
  const inner = src.replace(/^[\s\S]*?<template>/, "").replace(/<\/template>[\s\S]*$/, "");
  const script = (inner.match(/<script>([\s\S]*?)<\/script>/) || [, ""])[1];
  const body = inner.replace(/<script>[\s\S]*?<\/script>/, "");
  return `<!doctype html><html><head><meta charset="utf-8"><style>${fontCss}
      html,body{margin:0;width:${VW}px;height:${VH}px;overflow:hidden;background:transparent} *{box-sizing:border-box}</style>
      <base href="${pathToFileURL(proj + path.sep).href}"></head><body>${body}<script>${gsapJs}</script>
      <script>window.__timelines={};${UNITS_JS}</script><script>${script}</script></body></html>`;
}
