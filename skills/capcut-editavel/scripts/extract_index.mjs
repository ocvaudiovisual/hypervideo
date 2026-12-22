// Lê o index.html do HyperFrames num Chrome headless e grava, quadro a quadro (15 fps):
//   · cada <video> do index (takes): tempo, trecho da mídia, volume e, por quadro, a caixa na tela (centro, tamanho,
//     rotação), opacidade e a janela visível (recorte por pais com overflow escondido)
//   · os demais elementos do index ("sobras": fundos, molduras, logos, escurecimentos), separados em ATRÁS e NA FRENTE
//     do take principal pela ordem de pintura (z-index / ordem no HTML)
// Uso: node extract_index.mjs <projeto> <saida.json> [--size LxA]
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { puppeteer, chromeBin, gsapPath } from "./hf_env.mjs";

const args = process.argv.slice(2);
const si = args.indexOf("--size"); const size = si >= 0 ? args.splice(si, 2)[1] : "1080x1920";
const [VW, VH] = size.split("x").map(Number);
const [proj, outPath] = args;
const FPS = 15;
const gsapJs = fs.readFileSync(gsapPath(), "utf8");

const browser = await puppeteer().launch({ executablePath: chromeBin(), headless: true, args: ["--allow-file-access-from-files", "--hide-scrollbars", "--autoplay-policy=no-user-gesture-required"] });
try {
  const page = await browser.newPage();
  await page.setViewport({ width: VW, height: VH, deviceScaleFactor: 1 });
  // GSAP local (sem depender de internet); composições aninhadas não são carregadas (o index só hospeda)
  await page.setRequestInterception(true);
  page.on("request", r => {
    const u = r.url();
    if (/gsap(@[\d.]+)?\/dist\/gsap(\.min)?\.js|\/gsap\.min\.js/.test(u)) r.respond({ status: 200, contentType: "application/javascript", body: gsapJs });
    else if (/\.(mp4|mov|m4v|webm|mkv|wav|mp3|m4a|aac)(\?|$)/i.test(u)) r.abort();   // mídia não precisa tocar para medir
    else r.continue();
  });
  await page.evaluateOnNewDocument(() => { window.__timelines = window.__timelines || {}; });
  await page.goto(pathToFileURL(path.join(proj, "index.html")).href, { waitUntil: "load" });
  const info = await page.evaluate(() => {
    const root = document.querySelector('[data-composition-id="main"]') || document.body;
    const sel = el => {
      if (el.id) return "#" + CSS.escape(el.id);
      const parts = [];
      while (el && el !== root) {
        if (el.id) { parts.unshift("#" + CSS.escape(el.id)); break; }
        parts.unshift(`${el.tagName.toLowerCase()}:nth-child(${[...el.parentElement.children].indexOf(el) + 1})`); el = el.parentElement;
      }
      if (!parts[0] || !parts[0].startsWith("#")) parts.unshift(root.id ? "#" + CSS.escape(root.id) : "body");
      return parts.join(" > ");
    };
    const isHost = el => el.hasAttribute("data-composition-src");
    const vids = [...root.querySelectorAll("video")].filter(v => !v.closest("[data-composition-src]"));
    window.__vids = vids;
    // folhas: elementos que não contêm vídeo, cujo pai contém vídeo (ou é a raiz)
    const leaves = [];
    const walk = el => {
      for (const c of el.children) {
        if (["SCRIPT", "STYLE", "AUDIO", "TEMPLATE", "VIDEO"].includes(c.tagName) || isHost(c)) continue;
        if (vids.some(v => c.contains(v))) walk(c); else leaves.push(c);
      }
    };
    walk(root);
    // ordem de pintura entre uma folha e o take principal (o primeiro / mais longo)
    const z = el => { const cs = getComputedStyle(el); return cs.position !== "static" && cs.zIndex !== "auto" ? +cs.zIndex : 0; };
    const chain = el => { const out = []; for (let e = el; e && e !== root; e = e.parentElement) out.unshift(e); return out; };
    const main = vids.slice().sort((a, b) => (+b.dataset.duration || 0) - (+a.dataset.duration || 0))[0];
    // x é pintado antes (por baixo) de y?
    const before = (x, y) => {
      const A = chain(x), B = chain(y); let i = 0;
      while (i < A.length && i < B.length && A[i] === B[i]) i++;
      const a = A[i], b = B[i];
      if (!a) return true; if (!b) return false;
      if (z(a) !== z(b)) return z(a) < z(b);
      return [...a.parentElement.children].indexOf(a) < [...b.parentElement.children].indexOf(b);
    };
    const side = leaf => !main ? "front" : before(leaf, main) ? "back" : "front";
    return {
      videos: vids.map(v => ({ selector: sel(v), src: v.getAttribute("src"), start: +(v.dataset.start || 0), duration: +(v.dataset.duration || 0),
        mediaStart: +(v.dataset.mediaStart || v.dataset.playbackStart || 0), volume: v.dataset.volume != null ? +v.dataset.volume : 1,
        muted: v.muted || v.hasAttribute("muted"), fadeIn: +(v.dataset.fadeIn || 0), fadeOut: +(v.dataset.fadeOut || 0),
        rank: vids.filter(o => o !== v && before(o, v)).length, objectFit: getComputedStyle(v).objectFit, filter: getComputedStyle(v).filter, automation: v.getAttribute("data-automation"), grading: v.getAttribute("data-color-grading") })),
      leaves: leaves.map(l => ({ selector: sel(l), side: side(l) })),
      rootBg: getComputedStyle(root).backgroundColor + " " + getComputedStyle(root).backgroundImage,
    };
  });
  const dur = await page.evaluate(() => { const r = document.querySelector('[data-composition-id="main"]'); return r ? +r.dataset.duration : 0; });
  const samples = [];
  for (let f = 0; f <= Math.round(dur * FPS); f++) {
    const t = Math.min(f / FPS, dur - 0.001);
    samples.push(await page.evaluate((t, VW, VH) => {
      const tl = window.__timelines && window.__timelines.main; if (tl) tl.seek(t, false);
      return window.__vids.map(v => {
        let o = 1, vis = true;
        for (let e = v; e; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.display === "none" || cs.visibility === "hidden") vis = false; o *= parseFloat(cs.opacity); }
        // matriz acumulada até a página: centro, escala e rotação reais do elemento
        let m = new DOMMatrix();
        for (let e = v; e; e = e.parentElement) {
          const cs = getComputedStyle(e);
          if (cs.transform && cs.transform !== "none") {
            const [ox, oy] = cs.transformOrigin.split(" ").map(parseFloat);
            const r = e.getBoundingClientRect();
            m = new DOMMatrix().translate(ox, oy).multiply(new DOMMatrix(cs.transform)).translate(-ox, -oy).multiply(m);
          }
        }
        const sx = Math.hypot(m.a, m.b), rot = Math.atan2(m.b, m.a) * 180 / Math.PI;
        const r = v.getBoundingClientRect();   // caixa transformada (com rotação vira a caixa envolvente)
        const w = v.offsetWidth * sx, h = v.offsetHeight * sx;
        // janela visível: interseção com pais que cortam (overflow) e com o quadro
        let cx0 = 0, cy0 = 0, cx1 = VW, cy1 = VH;
        for (let e = v.parentElement; e; e = e.parentElement) {
          const cs = getComputedStyle(e);
          if (cs.overflow !== "visible" || cs.clipPath !== "none") { const q = e.getBoundingClientRect(); cx0 = Math.max(cx0, q.left); cy0 = Math.max(cy0, q.top); cx1 = Math.min(cx1, q.right); cy1 = Math.min(cy1, q.bottom); }
        }
        return { cx: r.left + r.width / 2, cy: r.top + r.height / 2, w, h, rot: Math.round(rot * 100) / 100, op: vis ? o : 0,
                 clip: [Math.round(cx0), Math.round(cy0), Math.round(cx1), Math.round(cy1)] };
      });
    }, t, VW, VH));
  }
  info.duration = dur; info.fps = FPS;
  info.videos.forEach((v, i) => { v.samples = samples.map(s => s[i]); });
  fs.writeFileSync(outPath, JSON.stringify(info, null, 1));
  console.error(`index: ${info.videos.length} take(s), ${info.leaves.filter(l => l.side === "back").length} sobra(s) atrás, ${info.leaves.filter(l => l.side === "front").length} na frente`);
} finally { await browser.close(); }
