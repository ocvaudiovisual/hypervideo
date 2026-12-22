// Lê os textos de cada composição HyperFrames (cenas e legendas) quadro a quadro num Chrome headless e grava um JSON com,
// para cada bloco de texto: texto exibido, trechos com estilo (família/tamanho/peso/cor), caixa na tela, quando aparece/some,
// a caixa colorida atrás dele (se houver) e se é "fixo" (vira texto nativo no CapCut) ou "animado" (contagem, movimento
// contínuo: fica na camada de vídeo).
// Uso: node extract_text.mjs <projeto> <saida.json> [--fonts manifesto.json] [--size LxA] <comp1:dur> [comp2:dur ...]
//   comp = id da composição (compositions/<id>.html). Sufixo "!" (ex.: legendas!) = legenda: sempre nativa.
//   manifesto = {"Família": {"400": "/caminho/Fam-Regular.ttf", ...}} (gerado pelo fonts.py)
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { pathToFileURL } from "node:url";
import { puppeteer, chromeBin, gsapPath } from "./hf_env.mjs";

const args = process.argv.slice(2);
const opt = (k) => { const i = args.indexOf(k); if (i < 0) return null; const v = args[i + 1]; args.splice(i, 2); return v; };
const fontsManifest = opt("--fonts");
const [VW, VH] = (opt("--size") || "1080x1920").split("x").map(Number);
const [proj, outPath, ...comps] = args;
if (!proj || !outPath || !comps.length) { console.error("uso: node extract_text.mjs <projeto> <saida.json> [--fonts m.json] [--size LxA] <comp:dur>..."); process.exit(2); }

const manifest = fontsManifest ? JSON.parse(fs.readFileSync(fontsManifest, "utf8")) : {};
const fontCss = Object.entries(manifest).flatMap(([fam, ws]) => Object.entries(ws).map(([w, f]) =>
  `@font-face{font-family:${JSON.stringify(fam)};font-weight:${w};src:url("${pathToFileURL(f).href}")}`)).join("\n");
const gsapJs = fs.readFileSync(gsapPath(), "utf8");

const FPS = 15;
const browser = await puppeteer().launch({ executablePath: chromeBin(), headless: true, args: ["--allow-file-access-from-files", "--hide-scrollbars"] });
const result = {};
try {
  for (const spec of comps) {
    const caption = spec.includes("!");
    const [id, durS] = spec.replace("!", "").split(":");
    const dur = parseFloat(durS);
    const src = fs.readFileSync(path.join(proj, "compositions", id + ".html"), "utf8");
    const inner = src.replace(/^[\s\S]*?<template>/, "").replace(/<\/template>[\s\S]*$/, "");
    const script = (inner.match(/<script>([\s\S]*?)<\/script>/) || [, ""])[1];
    const body = inner.replace(/<script>[\s\S]*?<\/script>/, "");
    const html = `<!doctype html><html><head><meta charset="utf-8"><style>${fontCss}
      html,body{margin:0;width:${VW}px;height:${VH}px;overflow:hidden;background:transparent} *{box-sizing:border-box}</style>
      <base href="${pathToFileURL(proj + path.sep).href}"></head><body>${body}<script>${gsapJs}</script>
      <script>window.__timelines={};</script><script>${script}</script></body></html>`;
    const tmp = path.join(os.tmpdir(), `cc_${id}_${process.pid}.html`);
    fs.writeFileSync(tmp, html);
    const page = await browser.newPage();
    await page.setViewport({ width: VW, height: VH, deviceScaleFactor: 1 });
    await page.goto(pathToFileURL(tmp).href, { waitUntil: "load" });
    await page.evaluate(() => document.fonts.ready);
    const units = await page.evaluate((cid) => {
      const root = document.getElementById(cid);
      const hasDirectText = el => [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      const isInline = el => ["SPAN", "B", "STRONG", "I", "EM", "BR", "SUP", "SUB"].includes(el.tagName);
      const cand = [...root.querySelectorAll("*")].filter(el => !el.closest("svg") && hasDirectText(el));
      const unitOf = el => {
        let u = el;
        while (u.parentElement && u.parentElement !== root) {
          const p = u.parentElement;
          if (hasDirectText(p) || [...p.children].every(isInline)) u = p; else break;
        }
        return u;
      };
      const set = [];
      for (const c of cand) { const u = unitOf(c); if (!set.includes(u)) set.push(u); }
      const sel = el => {
        if (el.id) return "#" + CSS.escape(el.id);
        const parts = [];
        while (el && el !== root) {
          if (el.id) { parts.unshift("#" + CSS.escape(el.id)); break; }
          const i = [...el.parentElement.children].indexOf(el) + 1;
          parts.unshift(`${el.tagName.toLowerCase()}:nth-child(${i})`); el = el.parentElement;
        }
        if (!parts[0].startsWith("#")) parts.unshift("#" + CSS.escape(root.id));
        return parts.join(" > ");
      };
      // caixa colorida atrás do bloco: o próprio bloco ou até 2 ancestrais que só contêm este texto
      const solid = c => { const m = c.match(/[\d.]+/g); return m && (m.length < 4 || +m[3] > 0.05); };
      const boxOf = el => {
        for (let b = el, k = 0; b && b !== root && k < 3; b = b.parentElement, k++) {
          if (b.innerText.trim() !== el.innerText.trim()) break;
          const cs = getComputedStyle(b);
          if (cs.backgroundImage !== "none" || solid(cs.backgroundColor)) return b;
        }
        return null;
      };
      window.__units = set; window.__boxes = set.map(boxOf);
      return set.map((u, i) => ({ sel: sel(u), boxSel: window.__boxes[i] ? sel(window.__boxes[i]) : null }));
    }, id);
    const tl = "window.__timelines[" + JSON.stringify(id) + "]";
    const frames = [];
    for (let f = 0; f <= Math.round(dur * FPS); f++) {
      const t = Math.min(f / FPS, dur - 0.001);
      frames.push(await page.evaluate((t, tlExpr) => {
        const tl = eval(tlExpr); tl.seek(t, false);
        const op = el => { let o = 1; for (let e = el; e; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.display === "none" || cs.visibility === "hidden") return 0; o *= parseFloat(cs.opacity); } return o; };
        // escala acumulada dos ancestrais (ex.: grupo encolhido para a zona segura): tamanho na tela = valor CSS × escala
        const scaleOf = el => { let k = 1; for (let e = el; e; e = e.parentElement) { const t = getComputedStyle(e).transform; if (t && t !== "none") { const m = new DOMMatrixReadOnly(t); k *= Math.hypot(m.a, m.b); } } return k; };
        const fam = cs => cs.fontFamily.split(",")[0].trim().replace(/^["']|["']$/g, "");
        const runs = el => {
          const out = []; const walk = n => {
            for (const c of n.childNodes) {
              if (c.nodeType === 3) {
                let s = c.textContent.replace(/\s+/g, " "); if (!s) continue;
                const cs = getComputedStyle(c.parentElement);
                if (cs.textTransform === "uppercase") s = s.toUpperCase();
                let o = 1; for (let e = c.parentElement; e && e !== el.parentElement; e = e.parentElement) o *= parseFloat(getComputedStyle(e).opacity);
                // escala dos ancestrais (ex.: grupo encolhido para a zona segura): o tamanho na tela é fonte × escala
                const k = scaleOf(c.parentElement);
                out.push({ s, family: fam(cs), size: parseFloat(cs.fontSize) * k, weight: +cs.fontWeight, color: cs.color, ls: cs.letterSpacing === "normal" ? "normal" : parseFloat(cs.letterSpacing) * k + "px", op: o });
              } else if (c.nodeType === 1) { if (c.tagName === "BR") out.push({ s: "\n" }); else if (!c.closest("svg")) walk(c); }
            }
          }; walk(el); return out;
        };
        return window.__units.map((el, i) => {
          // caixa justa das LETRAS (união dos nós de texto; ignora filhos decorativos como o brilho que atravessa a pílula)
          let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
          const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
          for (let n = tw.nextNode(); n; n = tw.nextNode()) {
            if (!n.textContent.trim() || n.parentElement.closest("svg")) continue;
            const rg = document.createRange(); rg.selectNodeContents(n);
            for (const q of rg.getClientRects()) { x0 = Math.min(x0, q.left); y0 = Math.min(y0, q.top); x1 = Math.max(x1, q.right); y1 = Math.max(y1, q.bottom); }
          }
          const r = { x: x0, y: y0, width: Math.max(0, x1 - x0), height: Math.max(0, y1 - y0) };
          const cs = getComputedStyle(el);
          // rotação acumulada (o carimbo gira no elemento pai)
          let rotDeg = 0;
          for (let e = el; e; e = e.parentElement) {
            const t = getComputedStyle(e).transform;
            if (t && t !== "none") { const m = new DOMMatrixReadOnly(t); rotDeg += Math.atan2(m.b, m.a) * 180 / Math.PI; }
          }
          let box = null; const b = window.__boxes[i];
          if (b) {
            const bs = getComputedStyle(b), br = b.getBoundingClientRect();
            // filhos que não são texto deste bloco (ex.: brilho que atravessa a pílula) impedem virar fundo nativo
            const deco = [...b.querySelectorAll("*")].some(c => !c.closest("svg") && !el.contains(c) && !c.contains(el) && c.getBoundingClientRect().width > 1 && getComputedStyle(c).opacity !== "0")
                      || [...b.querySelectorAll("svg,img,video,canvas")].length > 0;
            box = { x: br.left, y: br.top, w: br.width, h: br.height, bg: bs.backgroundColor, bgImage: bs.backgroundImage,
                    radius: parseFloat(bs.borderTopLeftRadius) || 0, radii: [bs.borderTopLeftRadius, bs.borderTopRightRadius, bs.borderBottomRightRadius, bs.borderBottomLeftRadius].join(" "),
                    borderW: parseFloat(bs.borderTopWidth) || 0, borderColor: bs.borderTopColor, shadow: bs.boxShadow, deco, op: op(b) };
          }
          return { op: op(el), x: r.x, y: r.y, w: r.width, h: r.height, rot: Math.round(rotDeg * 10) / 10,
                   text: el.innerText, runs: runs(el), align: cs.textAlign, lh: cs.lineHeight === "normal" ? "normal" : parseFloat(cs.lineHeight) * scaleOf(el) + "px", color: cs.color, shadow: cs.textShadow, box };
        });
      }, t, tl));
    }
    await page.close(); fs.unlinkSync(tmp);
    // análise por bloco
    const out = units.map(({ sel: selector, boxSel }, i) => {
      const fr = frames.map(f => f[i]);
      const vis = fr.map(f => f.op > 0.5 && f.w > 0);
      const first = vis.indexOf(true); const last = vis.lastIndexOf(true);
      if (first < 0) return null;
      const settleF = Math.min(last, first + Math.round(0.8 * FPS));
      const ref = fr[settleF];
      const texts = new Set(fr.slice(first, last + 1).map(f => f.text));
      let moving = false;
      for (let k = settleF; k <= Math.max(settleF, last - Math.round(0.3 * FPS)); k++) {
        const f = fr[k];
        if (Math.abs(f.x - ref.x) > 4 || Math.abs(f.y - ref.y) > 4 || Math.abs(f.w - ref.w) > 6 || Math.abs(f.rot - ref.rot) > 1) moving = true;
        if (!caption && Math.abs(f.op - ref.op) > 0.15) moving = true;
      }
      // rotação parada (ex.: carimbo inclinado) continua editável: o CapCut gira o texto igual
      const kind = caption ? "legenda" : (texts.size > 1 ? "animado:contagem" : moving ? "animado:movimento" : "fixo");
      // legenda: momento em que cada palavra acende (opacidade do trecho chega a 1)
      let words = null;
      if (caption) {
        words = ref.runs.filter(r => r.s !== "\n").map((r, j) => {
          const on = fr.findIndex((f, k) => k >= first && f.runs[j] && f.runs[j].op > 0.4);
          return { s: r.s, t: on < 0 ? first / FPS : on / FPS };
        });
      }
      // como entrou: subindo (dy), crescendo/encolhendo (escala) ou só aparecendo
      const f0 = fr[first];
      const entry = { dy: Math.round(f0.y - ref.y), scale: ref.w ? Math.round(f0.w / ref.w * 100) / 100 : 1 };
      // mudanças de cor durante a vida do bloco (ex.: palavra destacada da legenda fica preta sobre a caixa branca)
      const colorSteps = [];
      for (let k = first; k <= last; k++) {
        const c = fr[k].runs.map(r => r.color).join("|");
        if (!colorSteps.length || colorSteps[colorSteps.length - 1].c !== c) colorSteps.push({ t: k / FPS, c, runs: fr[k].runs.map(r => r.color) });
      }
      // caixa atrás do texto: vira fundo nativo do CapCut só se for cor sólida, sem contorno diferente, sem sombra,
      // sem enfeites dentro, cantos iguais e parada em relação às letras (senão continua na camada de vídeo)
      let bg = null;
      if (ref.box && kind === "fixo") {
        const B = ref.box, why = [];
        if (B.bgImage !== "none") why.push("gradiente/imagem");
        if (B.borderW > 0.5 && B.borderColor !== B.bg && !/rgba\([^)]*,\s*0\)$/.test(B.borderColor)) why.push("contorno");
        if (B.shadow !== "none") why.push("sombra/brilho");
        if (B.deco) why.push("enfeite dentro");
        if (new Set(B.radii.split(" ")).size > 1) why.push("cantos diferentes");
        if (Math.abs(B.op - ref.op) > 0.15) why.push("opacidade própria");
        for (let k = settleF; k <= last; k++) {
          const f = fr[k]; if (!f.box) continue;
          if (Math.abs((f.box.x - f.x) - (B.x - ref.x)) > 3 || Math.abs((f.box.w - f.w) - (B.w - ref.w)) > 3) { why.push("caixa se mexe sozinha"); break; }
        }
        bg = { selector: boxSel, color: B.bg, pad_x: Math.round((B.w - ref.w) / 2 * 10) / 10, pad_y: Math.round((B.h - ref.h) / 2 * 10) / 10,
               radius: Math.min(B.radius, B.h / 2), box_w: Math.round(B.w), box_h: Math.round(B.h), native: why.length === 0, why };
      }
      return { selector, kind, start: first / FPS, end: (last + 1) / FPS, box: { x: ref.x, y: ref.y, w: ref.w, h: ref.h }, rot: ref.rot,
               text: ref.text, runs: ref.runs, align: ref.align, lineHeight: ref.lh, color: ref.color, shadow: ref.shadow, words,
               entry, colorSteps, bg };
    }).filter(Boolean);
    result[id] = { dur, caption, units: out };
    console.error(`${id}: ${out.length} blocos (${out.filter(u => u.kind === "fixo" || u.kind === "legenda").length} editáveis, ${out.filter(u => u.bg && u.bg.native).length} com caixa nativa)`);
  }
} finally { await browser.close(); }
fs.writeFileSync(outPath, JSON.stringify(result, null, 1));
