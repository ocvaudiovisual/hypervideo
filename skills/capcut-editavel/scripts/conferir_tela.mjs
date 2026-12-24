// Confere o que o olho deixa passar (chamado pelo conferir_tela.py):
//   · ÁREA SEGURA: cada texto (e cada elemento com data-principal) em todos os quadros em que está parado na tela
//   · LEITURA (com --video): compara o texto que deveria aparecer com o quadro do vídeo final: letra coberta por outro desenho,
//     fundo sem contraste em volta da letra, desenho da mesma cor encostado nela
// Uso: node conferir_tela.mjs <projeto> <saida.json> --size LxA --fonts m.json --area '{...}' [--video final.mp4 --fps 30] <comp:início:dur>...
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { execFileSync } from "node:child_process";
import { pathToFileURL } from "node:url";
import { puppeteer, chromeBin, gsapPath, fontFaces, compHtml, UNITS_JS } from "./hf_env.mjs";

const args = process.argv.slice(2);
const opt = k => { const i = args.indexOf(k); return i < 0 ? null : args.splice(i, 2)[1]; };
const [VW, VH] = opt("--size").split("x").map(Number), video = opt("--video"), vfps = +(opt("--fps") || 30);
const fontCss = fontFaces(JSON.parse(fs.readFileSync(opt("--fonts"), "utf8"))), area = JSON.parse(opt("--area"));
const [proj, outPath, ...specs] = args;
const gsapJs = fs.readFileSync(gsapPath(), "utf8"), FPS = 15;
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "conferir_"));

const measure = (t, key) => {   // roda na página: caixa do DESENHO das letras (não da linha) e opacidade de cada item no tempo t
  const tl = window.__timelines[key]; if (tl) tl.seek(t, false);
  const g = window.__g ||= document.createElement("canvas").getContext("2d");
  return window.__itens.map(({ el, texto }) => {
    let op = 1, k = 1, rot = 0;
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e); if (cs.display === "none" || cs.visibility === "hidden") op = 0; op *= parseFloat(cs.opacity);
      if (cs.transform !== "none") { const m = new DOMMatrixReadOnly(cs.transform); k *= Math.hypot(m.a, m.b); rot += Math.atan2(m.b, m.a); }
    }
    let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
    const put = (l, a, r, b) => { x0 = Math.min(x0, l); y0 = Math.min(y0, a); x1 = Math.max(x1, r); y1 = Math.max(y1, b); };
    if (!texto) { const r = el.getBoundingClientRect(); if (r.width && r.height) put(r.left, r.top, r.right, r.bottom); }
    else {
      const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let n = tw.nextNode(); n; n = tw.nextNode()) {
        if (!n.textContent.trim() || n.parentElement.closest("svg")) continue;
        const cs = getComputedStyle(n.parentElement); let s = n.textContent; if (cs.textTransform === "uppercase") s = s.toUpperCase();
        g.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`; const m = g.measureText(s), reto = Math.abs(rot) < .02;
        const cima = reto ? (m.fontBoundingBoxAscent - m.actualBoundingBoxAscent) * k : 0, baixo = reto ? (m.fontBoundingBoxDescent - m.actualBoundingBoxDescent) * k : 0;
        const rg = document.createRange(); rg.selectNodeContents(n);
        for (const q of rg.getClientRects()) if (q.width) put(q.left, q.top + cima, q.right, q.bottom - baixo);
      }
    }
    return { op, b: [x0, y0, x1, y1], texto: texto ? el.innerText.replace(/\s+/g, " ").trim() : null };
  });
};

const analyse = async (mask, frame, boxes) => {   // roda numa página vazia: máscara das letras x quadro final
  const load = async u => { const i = new Image(); i.src = u; await i.decode(); const c = document.createElement("canvas"); c.width = i.width; c.height = i.height;
    const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(i, 0, 0); return g; };
  const M = await load(mask), F = await load(frame), W = M.canvas.width, H = M.canvas.height;
  const lum = (r, g, b) => { const f = v => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }; return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
  return boxes.map(b => {
    const x0 = Math.max(0, Math.floor(b[0]) - 8), y0 = Math.max(0, Math.floor(b[1]) - 8), w = Math.min(W, Math.ceil(b[2]) + 8) - x0, h = Math.min(H, Math.ceil(b[3]) + 8) - y0;
    if (w < 4 || h < 4) return null;
    const m = M.getImageData(x0, y0, w, h).data, f = F.getImageData(x0, y0, w, h).data, on = i => m[i * 4 + 3] >= 230;
    const dif = (i, j) => Math.max(Math.abs(f[i * 4] - m[j * 4]), Math.abs(f[i * 4 + 1] - m[j * 4 + 1]), Math.abs(f[i * 4 + 2] - m[j * 4 + 2]));
    let n = 0, cob = 0, anel = 0, baixo = 0, igual = 0; const dono = new Int32Array(w * h).fill(-1), dist = new Uint8Array(w * h); let fila = [];
    for (let i = 0; i < w * h; i++) if (on(i)) {
      dono[i] = i; fila.push(i); const x = i % w, y = (i / w) | 0;
      if (x > 1 && y > 1 && x < w - 2 && y < h - 2 && on(i - 1) && on(i + 1) && on(i - w) && on(i + w) && on(i - 2) && on(i + 2)) { n++; if (dif(i, i) > 80) cob++; }
    }
    if (n < 30) return null;
    for (let d = 1; d <= 6; d++) { const prox = [];   // anel de 3 a 6 px em volta: cada ponto comparado com a cor da letra mais próxima
      for (const i of fila) { const x = i % w; for (const j of [x ? i - 1 : -1, x < w - 1 ? i + 1 : -1, i - w, i + w]) if (j >= 0 && j < w * h && dono[j] < 0) {
        dono[j] = dono[i]; dist[j] = d; prox.push(j);
        if (d >= 3 && m[j * 4 + 3] === 0) { const c = dono[i], a = lum(f[j * 4], f[j * 4 + 1], f[j * 4 + 2]), z = lum(m[c * 4], m[c * 4 + 1], m[c * 4 + 2]);
          anel++; if ((Math.max(a, z) + .05) / (Math.min(a, z) + .05) < 1.7) baixo++; if (dif(j, c) < 40) igual++; } } }
      fila = prox; }
    return { px: n, coberto: cob / n, sem_contraste: anel ? baixo / anel : 0, mesma_cor: anel ? igual / anel : 0 };
  });
};

const molde = t => t && t.replace(/\d[\d.,]*/g, "#");   // contagem 0→100 é um bloco só

const browser = await puppeteer().launch({ executablePath: chromeBin(), headless: true, args: ["--allow-file-access-from-files", "--hide-scrollbars"] });
const out = [];
try {
  const mesa = await browser.newPage();
  for (const spec of ["main:0:0", ...specs]) {
    const [id, ini, d] = spec.split(":"), start = +ini, isIndex = id === "main";
    const page = await browser.newPage(); await page.setViewport({ width: VW, height: VH, deviceScaleFactor: 1 });
    if (isIndex) {
      await page.setRequestInterception(true);
      page.on("request", r => { const u = r.url();
        if (/gsap(@[\d.]+)?\/dist\/gsap(\.min)?\.js|\/gsap\.min\.js/.test(u)) r.respond({ status: 200, contentType: "application/javascript", body: gsapJs });
        else if (/\.(mp4|mov|m4v|webm|mkv|wav|mp3|m4a|aac)(\?|$)/i.test(u)) r.abort(); else r.continue(); });
      await page.evaluateOnNewDocument("window.__timelines = window.__timelines || {};" + UNITS_JS);
      await page.goto(pathToFileURL(path.join(proj, "index.html")).href, { waitUntil: "load" }); await page.addStyleTag({ content: fontCss });
    } else {
      const tmp = path.join(tmpDir, id + ".html"); fs.writeFileSync(tmp, compHtml(proj, id, fontCss, gsapJs, VW, VH));
      await page.goto(pathToFileURL(tmp).href, { waitUntil: "load" });
    }
    const dur = isIndex ? await page.evaluate(() => +document.querySelector('[data-composition-id="main"]').dataset.duration) : +d;
    const nomes = await page.evaluate(id => {
      const root = document.querySelector(`[data-composition-id="${id}"]`) || document.getElementById(id);
      const livre = el => !el.closest("[data-enfeite]");
      window.__itens = [...window.__textUnits(root).filter(livre).map(el => ({ el, texto: true })),
                        ...[...root.querySelectorAll("[data-principal]")].filter(livre).map(el => ({ el, texto: false }))];
      return window.__itens.map(({ el }) => el.dataset.principal || el.id || el.className || el.tagName.toLowerCase());
    }, id);
    if (!nomes.length) { await page.close(); continue; }
    await page.evaluate(() => document.fonts.ready);
    const fr = []; for (let k = 0; k < Math.round(dur * FPS); k++) fr.push(await page.evaluate(measure, k / FPS, id));
    const visto = new Map();   // quadro do vídeo -> itens a ler nele
    nomes.forEach((nome, i) => {
      // cada aparição é uma janela: um bloco pode sumir e voltar com outro texto
      for (let a = 0; a < fr.length; a++) {
        if (fr[a][i].op <= .5 || fr[a][i].b[0] > 1e8) continue;
        let z = a; while (z + 1 < fr.length && fr[z + 1][i].op > .5 && molde(fr[z + 1][i].texto) === molde(fr[a][i].texto)) z++;
        const n = z - a + 1, s0 = a + Math.min(Math.round(.8 * FPS), Math.floor(n * .6)), s1 = Math.max(s0, z - Math.min(Math.round(.3 * FPS), Math.floor(n * .2)));
        const it = { comp: id, nome, texto: fr[z][i].texto, de: start + a / FPS, ate: start + (z + 1) / FPS, fora: [0, 0, 0, 0], leitura: [] };
        for (let k = s0; k <= s1; k++) { const [l, t, r, b] = fr[k][i].b, dir = b > area.y_botoes ? area.dir_botoes : area.dir;
          it.fora = [area.esq - l, area.topo - t, r - dir, b - area.base].map((v, j) => Math.max(it.fora[j], Math.round(v))); }
        if (!area.vale) it.fora = [0, 0, 0, 0];
        out.push(it);
        if (video && it.texto) for (const k of new Set([s0, s1])) { const q = Math.round((start + k / FPS) * vfps); if (!visto.has(q)) visto.set(q, []); visto.get(q).push({ it, i }); }
        a = z;
      }
    });
    if (video) {
      await page.addStyleTag({ content: "*,*::before,*::after{background:transparent!important;box-shadow:none!important;text-shadow:none!important;border-color:transparent!important} img,svg,video,canvas{visibility:hidden!important}" });
      for (const [q, L] of [...visto].sort((a, b) => a[0] - b[0])) {
        const m = await page.evaluate(measure, q / vfps - start, id), png = path.join(tmpDir, "q.png");
        const mask = await page.screenshot({ omitBackground: true, encoding: "base64" });
        execFileSync("ffmpeg", ["-v", "error", "-y", "-ss", String(Math.max(0, (q - .5) / vfps)), "-i", video, "-frames:v", "1", "-vf", `scale=${VW}:${VH}`, png]);
        const r = await mesa.evaluate(analyse, "data:image/png;base64," + mask, "data:image/png;base64," + fs.readFileSync(png).toString("base64"), L.map(({ i }) => m[i].b));
        L.forEach(({ it }, j) => { if (r[j]) it.leitura.push({ t: q / vfps, ...r[j] }); });
      }
    }
    await page.close();
  }
} finally { await browser.close(); fs.rmSync(tmpDir, { recursive: true, force: true }); }
fs.writeFileSync(outPath, JSON.stringify(out, null, 1));
