// Captura uma página HTML como PNG com fundo transparente (usa o Chrome do HyperFrames). Usado para o escurecimento fixo (#scrim).
// Uso: node shot.mjs <pagina.html> <saida.png> [LxA]
import path from "node:path";
import { pathToFileURL } from "node:url";
import { puppeteer, chromeBin } from "./hf_env.mjs";

const [page, out, size = "1080x1920"] = process.argv.slice(2);
const [w, h] = size.split("x").map(Number);
const browser = await puppeteer().launch({ executablePath: chromeBin(), headless: true, args: ["--allow-file-access-from-files"] });
const p = await browser.newPage();
await p.setViewport({ width: w, height: h });
await p.goto(pathToFileURL(path.resolve(page)).href, { waitUntil: "load" });
await p.screenshot({ path: out, omitBackground: true });
await browser.close();
