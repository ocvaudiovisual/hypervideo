#!/usr/bin/env python3
# Converte um projeto HyperFrames (index.html + compositions/) num projeto do CapCut desktop editável (Mac e Windows):
#   · todos os takes do index (em sequência ou sobrepostos), com escala/posição/rotação/opacidade em quadros-chave,
#     recorte, volume (fixo ou em curva), fades e temperatura de cor
#   · o que mais estiver no index (fundos, molduras, logos, escurecimentos) vira camada transparente atrás ou na frente
#   · cada cena animada vira camada de vídeo transparente (ProRes 4444) SEM os textos editáveis
#   · os textos fixos das cenas e as legendas viram TEXTO NATIVO do CapCut (fonte, cor, tamanho, posição e tempo iguais);
#     caixas de cor sólida atrás deles viram o fundo nativo do texto (crescem junto com o texto)
#   · textos animados (contagem, movimento contínuo) continuam dentro da camada de vídeo
#   · efeitos sonoros e música: um clipe por som, com curva de volume; nível ajustado para soar como o vídeo final (--reference)
# Uso: python hf_to_capcut.py <projeto> --name "NOME NO CAPCUT" [--media <pasta>] [--reference final.mp4] [--force-render]
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, sys, re, json, html, math, shutil, hashlib, argparse, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SK = os.path.dirname(HERE)
# usa o Python do ambiente da skill (.venv, criado pelo instalador) se este não tiver fontTools
try:
    import fontTools  # noqa: F401
except ImportError:
    venv_py = os.path.join(SK, ".venv", "Scripts" if os.name == "nt" else "bin", "python.exe" if os.name == "nt" else "python")
    if os.path.exists(venv_py) and os.path.abspath(sys.executable) != os.path.abspath(venv_py):
        sys.exit(subprocess.call([venv_py, os.path.abspath(__file__), *sys.argv[1:]]))
sys.path.insert(0, HERE)
import capcut_lib as C
import fonts as F
import check

ap = argparse.ArgumentParser(description="HyperFrames → projeto editável do CapCut")
ap.add_argument("project", help="pasta do projeto HyperFrames (com index.html e compositions/)")
ap.add_argument("--name", required=True, help="nome do projeto na lista do CapCut")
ap.add_argument("--media", help="pasta fixa para as mídias (o CapCut aponta para ela; não mova depois). Padrão: <projeto>/capcut/midias")
ap.add_argument("--reference", help="MP4 final renderizado: o volume dos clipes é ajustado para a mesma loudness")
ap.add_argument("--target-lufs", type=float, help="em vez de --reference: loudness alvo do mix (ex.: -14)")
ap.add_argument("--no-native-boxes", action="store_true", help="manter todas as caixas atrás dos textos na camada de vídeo")
ap.add_argument("--atualizar", action="store_true", help="mudar o projeto que já existe com esse nome, mantendo o que foi editado à mão no CapCut")
ap.add_argument("--force-render", action="store_true", help="renderizar de novo todas as camadas")
a = ap.parse_args()
PROJ = os.path.abspath(a.project)
if not os.path.isfile(os.path.join(PROJ, "index.html")): raise SystemExit(f"não achei index.html em {PROJ}")
if not check.run(verbose=False):
    check.run(verbose=True); raise SystemExit(1)
NPX = shutil.which("npx")
_, _dst = C.Draft(a.name)._folder()   # descobre antes dos renders, que demoram
if os.path.exists(_dst) != a.atualizar:
    raise SystemExit(f"não achei o projeto {_dst}: rode sem --atualizar para criar" if a.atualizar else f"já existe: {_dst} — para mudar este projeto use --atualizar; para um vídeo novo use outro nome")
if a.atualizar and C.capcut_open(): raise SystemExit("feche o CapCut antes de atualizar: ele grava por cima do projeto ao fechar")

MEDIA = os.path.abspath(a.media or os.path.join(PROJ, "capcut", "midias"))
os.makedirs(os.path.join(MEDIA, "sfx"), exist_ok=True)
WORK = os.path.join(PROJ, "capcut"); os.makedirs(WORK, exist_ok=True)

# ------------------------------------------------------------------ 0 · fontes (o CapCut só usa fonte instalada e estática)
manifest, warns, new_fonts = F.resolve(PROJ, C.install_font)
for w in warns: print("aviso:", w, flush=True)
if new_fonts: print("fontes instaladas:", ", ".join(new_fonts), "— reinicie o CapCut antes de abrir o projeto", flush=True)
C.FONT_MAP.update({fam: {int(w): p for w, p in ws.items()} for fam, ws in manifest.items()})
C.FONT_MAP["*"] = C.FONT_MAP.get(F.FALLBACK) or next(iter(C.FONT_MAP.values()))
FONTS_JSON = os.path.join(WORK, "fontes.json")
json.dump(manifest, open(FONTS_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ------------------------------------------------------------------ 1 · ler o index.html
idx = open(os.path.join(PROJ, "index.html"), encoding="utf-8").read()
def attrs(tag):
    return {k: html.unescape(v or w) for k, v, w in re.findall(r"""([\w-]+)=(?:"([^"]*)"|'([^']*)')""", tag)}
root = attrs(re.search(r'<div[^>]*data-composition-id="main"[^>]*>', idx).group(0))
DUR = float(root["data-duration"])
VW, VH = int(root.get("data-width", 1080)), int(root.get("data-height", 1920))
RES = (re.search(r'<html[^>]*data-resolution="([^"]+)"', idx) or [None, "portrait" if VH > VW else "landscape"])[1]
hosts = []
for m in re.finditer(r'<div[^>]*data-composition-src="[^"]+"[^>]*>', idx, re.S):
    h = attrs(m.group(0))
    hosts.append({"id": h["data-composition-id"], "src": h["data-composition-src"], "start": float(h["data-start"]),
                  "dur": float(h["data-duration"]), "caption": h.get("data-track-kind") == "captions"})
sfx = []
for m in re.finditer(r'<audio[^>]*>', idx):
    h = attrs(m.group(0))
    if "src" not in h: continue
    sfx.append({"id": h.get("id"), "src": os.path.join(PROJ, h["src"]), "start": float(h.get("data-start", 0)),
                "dur": float(h.get("data-duration") or C.probe_dur(os.path.join(PROJ, h["src"]))),
                "vol": 0.0 if "muted" in m.group(0) else float(h.get("data-volume", 1)),
                "src_start": float(h.get("data-media-start") or h.get("data-playback-start") or 0), "automation": h.get("data-automation"),
                "fade": (float(h.get("data-fade-in", 0)), float(h.get("data-fade-out", 0)))})
avisos = []
if re.search(r"[{,]\s*volume\s*:", idx): avisos.append("volume animado no GSAP não foi levado: use data-automation no <video>/<audio>")

def curva(raw, vol, dur, nome):
    """data-automation -> quadros-chave de volume [(tempo no clipe, ganho)]; avisa o que não tem equivalente"""
    if not raw or vol <= 0: return []
    try:
        fora = sorted({l["target"] for l in json.loads(raw)["lanes"]} - {"volume"})
        if fora: avisos.append(f"{nome}: automação de {', '.join(fora)} não foi levada (só a de volume vai)")
        return C.volume_curve(raw, vol, dur)
    except (ValueError, KeyError, TypeError) as e:
        avisos.append(f"{nome}: data-automation ilegível ({e}); o volume ficou fixo"); return []

def temperatura(raw, nome):
    """data-color-grading -> temperature do CapCut; avisa se havia mais ajuste de cor, que não tem equivalente medido"""
    try:
        temp, resto = C.temperature(raw)
        if resto: avisos.append(f"{nome}: do ajuste de cor (data-color-grading) só a temperatura foi levada; faça o resto no CapCut")
        return temp
    except (ValueError, AttributeError, TypeError, ZeroDivisionError) as e:
        avisos.append(f"{nome}: data-color-grading não reconhecido ({e}); cor não levada"); return 0.0

# takes, movimento de câmera e sobras do index (Chrome headless, quadro a quadro)
IDXJ = os.path.join(WORK, "index.json")
subprocess.run(["node", os.path.join(HERE, "extract_index.mjs"), PROJ, IDXJ, "--size", f"{VW}x{VH}"], check=True)
I = json.load(open(IDXJ, encoding="utf-8"))
FPS = I["fps"]
if not I["videos"]: avisos.append("o index não tem <video>: o projeto terá só as camadas")

# ------------------------------------------------------------------ 2 · ler os textos (Chrome headless, quadro a quadro)
TXT = os.path.join(WORK, "textos.json")
specs = [f'{h["id"]}{"!" if h["caption"] else ""}:{h["dur"]}' for h in hosts]
if specs:
    subprocess.run(["node", os.path.join(HERE, "extract_text.mjs"), PROJ, TXT, "--fonts", FONTS_JSON, "--size", f"{VW}x{VH}", *specs], check=True)
    T = json.load(open(TXT, encoding="utf-8"))
else:
    T = {}
EDIT = {"fixo", "legenda"}
MIN_PAD = C.CAL["bg"]["pad_x_base_em"]   # o fundo do CapCut nunca é mais justo que isso (em × fonte)
for _h in T.values():
    for _u in _h["units"]:
        b = _u.get("bg")
        if b and b["native"]:
            fpx = max((r.get("size") or 0) for r in _u["runs"])
            if min(b["pad_x"], b["pad_y"]) < MIN_PAD * fpx - 6:   # ficaria visivelmente maior que o original
                b["native"] = False; b["why"].append("caixa justa demais para o fundo do CapCut")
def native_bg(u):
    return (not a.no_native_boxes) and u["kind"] in EDIT and u.get("bg") and u["bg"]["native"]

# ------------------------------------------------------------------ 3 · camadas transparentes (render HyperFrames → ProRes 4444)
ROOT_TPL = """<!doctype html>
<html lang="pt-BR" data-resolution="{res}"><head><meta charset="UTF-8" /><meta name="viewport" content="width={w}, height={h}" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>* {{ margin: 0; padding: 0; box-sizing: border-box; }} html, body {{ margin: 0; width: {w}px; height: {h}px; overflow: hidden; background: transparent; }}
#root {{ position: relative; width: 100%; height: 100%; overflow: hidden; }}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{du}" data-width="{w}" data-height="{h}">
  <div id="{cid}" data-composition-id="{cid}" data-composition-src="{src}" data-start="0" data-duration="{du}" data-track-index="3" data-width="{w}" data-height="{h}"></div>
</div>
<script>const tl = gsap.timeline({{ paused: true }}); tl.set({{}}, {{}}, {du}); window.__timelines["main"] = tl;</script>
</body></html>"""

def render(root_file, out, extra_key=""):
    """renderiza <root_file> (na pasta do projeto) como MOV transparente; pula se nada mudou"""
    key = hashlib.md5((open(os.path.join(PROJ, root_file), "rb").read() + extra_key.encode() + f"|{VW}x{VH}".encode())).hexdigest()
    stamp = out + ".md5"
    if a.force_render or not os.path.exists(out) or not os.path.exists(stamp) or open(stamp).read() != key:
        print("render:", os.path.basename(out), flush=True)
        subprocess.run([NPX, "hyperframes", "render", "-c", root_file, "--format", "mov", "--output", out, "--quiet"], check=True, cwd=PROJ)
        open(stamp, "w").write(key)
    return out

def frames(mov, filt):
    """quadros pequenos (4 por segundo) de um MOV como bytes crus"""
    return subprocess.run(["ffmpeg", "-v", "error", "-i", mov, "-vf", f"fps=4,{filt}", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout

def layer_kind(mov):
    """'vazia' (nada visível), 'parada' (igual do começo ao fim) ou 'animada'"""
    if max(frames(mov, "alphaextract,scale=64:64:flags=area,format=gray") or b"\0") <= 2: return "vazia"
    raw = frames(mov, "scale=64:64:flags=area,format=rgba")
    n = 64 * 64 * 4
    uniq = {hashlib.md5(raw[i:i + n]).hexdigest() for i in range(0, len(raw) - n + 1, n)}
    return "parada" if len(uniq) <= 1 else "animada"

def still(mov, png):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", mov, "-frames:v", "1", "-pix_fmt", "rgba", png], check=True)
    return png

# 3a · cenas e legendas, sem os textos que viram nativos
layers = {}
for h in hosts:
    units = T.get(h["id"], {}).get("units", [])
    hide = [u["selector"] for u in units if u["kind"] in EDIT]
    boxes = [u["bg"]["selector"] for u in units if native_bg(u)]
    comp = open(os.path.join(PROJ, h["src"]), encoding="utf-8").read()
    css = "\n".join(f"{s}, {s} * {{ color: transparent !important; text-shadow: none !important; -webkit-text-stroke-color: transparent !important; }}" for s in hide)
    css += "\n" + "\n".join(f"{s} {{ background: transparent !important; border-color: transparent !important; }}" for s in boxes)
    cc_src = h["src"].replace(".html", "__cc.html")
    open(os.path.join(PROJ, cc_src), "w", encoding="utf-8").write(comp.replace("</style>", css + "\n</style>", 1) if "</style>" in comp
                                                                  else comp.replace("<template>", f"<template><style>{css}</style>", 1))
    root_file = f"capcut_{h['id']}.html"
    open(os.path.join(PROJ, root_file), "w", encoding="utf-8").write(ROOT_TPL.format(du=h["dur"], cid=h["id"], src=cc_src, w=VW, h=VH, res=RES))
    out = render(root_file, os.path.join(MEDIA, f"anim_{h['id']}.mov"), open(os.path.join(PROJ, cc_src), "rb").read().decode("utf-8", "ignore"))
    kind = layer_kind(out)
    if kind == "vazia": continue          # só tinha texto (já nativo): nada para pôr na timeline
    layers[h["id"]] = (still(out, out[:-4] + ".png"), "photo") if kind == "parada" else (out, "video")

# 3b · sobras do index: o que fica ATRÁS e o que fica NA FRENTE dos takes
def media_rect(v, smp, mw, mh):
    """(escala na tela, retângulo da mídia na tela) conforme object-fit"""
    fit = v["objectFit"]
    s = max(smp["w"] / mw, smp["h"] / mh) if fit in ("cover", "fill") else min(smp["w"] / mw, smp["h"] / mh) if fit in ("contain", "scale-down") else smp["w"] / mw
    W, H = mw * s, mh * s
    return s, (smp["cx"] - W / 2, smp["cy"] - H / 2, smp["cx"] + W / 2, smp["cy"] + H / 2)

def probe_wh(p):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation",
                                   "-of", "json", p], capture_output=True, text=True).stdout)
    st = j["streams"][0]; w, h = st["width"], st["height"]
    rot = next((abs(int(sd.get("rotation", 0))) for sd in st.get("side_data_list", []) if "rotation" in sd), 0)
    return (h, w) if rot in (90, 270) else (w, h)

for v in I["videos"]:
    v["path_src"] = os.path.join(PROJ, v["src"])
    v["mw"], v["mh"] = probe_wh(v["path_src"])

def covered(k):
    """algum take cobre o quadro inteiro, opaco, no quadro k?"""
    t = k / FPS
    for v in I["videos"]:
        smp = v["samples"][k]
        if not (v["start"] <= t < v["start"] + v["duration"]) or smp["op"] < 0.99 or abs(smp["rot"]) > 0.1: continue
        _, (x0, y0, x1, y1) = media_rect(v, smp, v["mw"], v["mh"])
        c = smp["clip"]
        if max(x0, c[0]) <= 1 and max(y0, c[1]) <= 1 and min(x1, c[2]) >= VW - 1 and min(y1, c[3]) >= VH - 1: return True
    return False

def index_layer(side):
    leaves = [l["selector"] for l in I["leaves"] if l["side"] == side]
    if not leaves and side == "front": return None
    if side == "back" and all(covered(k) for k in range(len(I["videos"][0]["samples"]) if I["videos"] else 0) if k / FPS < DUR - 1e-6) and I["videos"]:
        return None   # os takes cobrem tudo o tempo todo: o que está atrás nunca aparece
    hdoc = re.sub(r'<audio\b[^>]*>(\s*</audio>)?', '', idx)
    hdoc = re.sub(r'<div[^>]*data-composition-src="[^"]+"[^>]*>\s*</div>', '', hdoc, flags=re.S)
    # o render do HyperFrames desenha os vídeos por fora do CSS: troca cada <video> por um bloco vazio do mesmo tamanho
    hdoc = re.sub(r'<video\b([^>]*)>(.*?)</video>', lambda m: "<div" + re.sub(r"""\s(src|data-has-audio|data-volume|data-media-start|data-playback-start|data-automation|data-color-grading)=("[^"]*"|'[^']*')""", "", m.group(1)).replace(" muted", "") + "></div>", hdoc, flags=re.S)
    other = [l["selector"] for l in I["leaves"] if l["side"] != side]
    css = "\n".join(f"{s} {{ visibility: hidden !important; }}" for s in other)
    if side == "front":
        css += '\nhtml, body, [data-composition-id="main"] { background: transparent !important; }'
    hdoc = hdoc.replace("</head>", f"<style>{css}</style></head>", 1)
    root_file = f"capcut__{'atras' if side == 'back' else 'frente'}.html"
    open(os.path.join(PROJ, root_file), "w", encoding="utf-8").write(hdoc)
    out = render(root_file, os.path.join(MEDIA, f"index_{'atras' if side == 'back' else 'frente'}.mov"))
    kind = layer_kind(out)
    if kind == "vazia": return None
    return (still(out, out[:-4] + ".png"), "photo") if kind == "parada" else (out, "video")

BACK, FRONT = index_layer("back"), index_layer("front")

# ------------------------------------------------------------------ 4 · mídias numa pasta fixa
def put(src, rel):
    dst = os.path.join(MEDIA, rel)
    if os.path.abspath(src) != os.path.abspath(dst) and (not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src)):
        shutil.copy2(src, dst)
    return dst
os.makedirs(os.path.join(MEDIA, "takes"), exist_ok=True)
for v in I["videos"]:
    v["path"] = put(v["path_src"], "takes/" + os.path.basename(v["src"]))
    v["vol"] = 0.0 if v["muted"] else v["volume"]
    v["len"] = min(v["duration"], C.probe_dur(v["path"]) - v["mediaStart"], DUR - v["start"])
    v["curve"] = curva(v["automation"], v["vol"], v["len"], v["selector"])
for s in sfx:
    s["path"] = put(s["src"], "sfx/" + os.path.basename(s["src"]))
    lib = s["src"] + ".capcut.json"   # som da biblioteca do CapCut (sons_capcut.py)
    s["library"] = json.load(open(lib, encoding="utf-8")) if os.path.exists(lib) else None
    s["curve"] = curva(s["automation"], s["vol"], s["dur"], os.path.basename(s["src"]))

# ------------------------------------------------------------------ 5 · volume: mesmo nível do vídeo final
def loudness(cmd_inputs, filt):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *cmd_inputs, "-filter_complex", filt + ",loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr)
    if not m: return None
    j = json.loads(m.group(0)); return float(j["input_i"]), float(j["input_tp"])
def has_audio(p):
    return bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", p],
                               capture_output=True, text=True).stdout.strip())
def volume_expr(vol, curve):
    """opções do filtro volume do ffmpeg: ganho fixo ou a curva em retas (soma de trechos: "if" aninhado estoura o limite do ffmpeg)"""
    if not curve: return f"{vol}"
    parts = [f"{curve[0][1]:.5f}*lt(t,{curve[0][0]:.4f})", f"{curve[-1][1]:.5f}*gte(t,{curve[-1][0]:.4f})"]
    parts += [f"gte(t,{t0:.4f})*lt(t,{t1:.4f})*({v0:.5f}+(t-{t0:.4f})*{(v1 - v0) / (t1 - t0):.6f})" for (t0, v0), (t1, v1) in zip(curve, curve[1:])]
    return f"'{'+'.join(parts)}':eval=frame"
gain = 1.0
if a.reference or a.target_lufs is not None:
    ins, parts = [], []
    clips = [(v["path"], v["start"], v["mediaStart"], v["len"], volume_expr(v["vol"], v["curve"])) for v in I["videos"] if v["vol"] > 0 and has_audio(v["path"])]
    clips += [(s["path"], s["start"], s["src_start"], s["dur"], volume_expr(s["vol"], s["curve"])) for s in sfx if s["vol"] > 0]
    for k, (p, st, ss, ln, vol) in enumerate(clips):
        ins += ["-i", p]
        parts.append(f"[{k}:a]atrim={ss}:{ss + ln},asetpts=PTS-STARTPTS,volume={vol},adelay={int(st * 1000)}:all=1[a{k}]")
    if parts:
        filt = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(len(parts))) + f"amix=inputs={len(parts)}:normalize=0:duration=longest,atrim=0:{DUR}"
        mix = loudness(ins, filt)
        if a.reference:
            ref = loudness(["-i", os.path.abspath(a.reference)], "[0:a]anull"); target = ref and ref[0]
        else:
            target = a.target_lufs
        if mix and target is not None and mix[0] > -70:
            g_db = max(-30.0, min(20.0, target - mix[0]))
            gain = 10 ** (g_db / 20)
            print(f"volume: mix {mix[0]:.1f} LUFS → alvo {target:.1f} LUFS ({g_db:+.1f} dB em todos os clipes)", flush=True)
            if mix[1] + g_db > -0.5:
                avisos.append(f"picos chegam a {mix[1] + g_db:+.1f} dBTP sem o limitador do vídeo final — abaixe uns dB no CapCut se ouvir distorção")

# ------------------------------------------------------------------ 6 · montar o projeto
d = C.Draft(a.name, VW, VH)

class Lanes:
    """aloca segmentos em faixas sem sobreposição, criando faixas quando preciso (a 1ª de vídeo pode ser a principal)"""
    def __init__(self, ttype, overlay=True, first_main=False): self.t, self.o, self.m, self.tracks, self.ends = ttype, overlay, first_main, [], []
    def get(self, start, end):
        for i, e in enumerate(self.ends):
            if e <= start + 1e-4: self.ends[i] = end; return self.tracks[i], i
        main = self.m and not self.tracks
        self.tracks.append(d.track(self.t, self.o and not main)); self.ends.append(end); return self.tracks[-1], len(self.tracks) - 1

def simplify(pts, tol):
    """menos quadros-chave: mantém só os pontos que a reta entre vizinhos não explica (erro > tol)"""
    if len(pts) <= 2: return pts
    out, i = [pts[0]], 0
    while i < len(pts) - 1:
        j = i + 1
        while j + 1 < len(pts):
            (t0, v0), (t1, v1) = pts[i], pts[j + 1]
            if any(abs(v0 + (v1 - v0) * (pts[k][0] - t0) / (t1 - t0) - pts[k][1]) > tol for k in range(i + 1, j + 1)): break
            j += 1
        out.append(pts[j]); i = j
    return out

ri = 0
if BACK:   # o que está atrás vira a faixa principal; os takes vão por cima
    C.key("index:atras"); tr = d.track("video"); d.video(tr, d.media(BACK[0], BACK[1], w=VW, h=VH), 0, 0, DUR, ri); ri += 1
# uma pilha de faixas por nível de pintura: quem está por cima no HTML fica em faixa de cima no CapCut
# nível de pintura só conta entre takes que se sobrepõem no tempo (takes em sequência ficam na mesma faixa)
_ov = lambda a, b: a["start"] < b["start"] + b["len"] - 1e-3 and b["start"] < a["start"] + a["len"] - 1e-3
for v in I["videos"]: v["_r"] = sum(1 for o in I["videos"] if o is not v and o.get("rank", 0) < v.get("rank", 0) and _ov(o, v))
for v in I["videos"]: v["rank"] = v.pop("_r")
ranks = sorted({v.get("rank", 0) for v in I["videos"]})
take_lanes = {r: Lanes("video", first_main=(not BACK and r == ranks[0])) for r in ranks}
TOL = {"KFTypeScaleX": 0.004, "KFTypePositionX": 0.002, "KFTypePositionY": 0.002, "KFTypeRotation": 0.3, "KFTypeAlpha": 0.02}
n_kf = n_temp = 0
for v in sorted(I["videos"], key=lambda x: (x.get("rank", 0), x["start"])):
    if v["len"] <= 0.02: continue
    mw, mh = v["mw"], v["mh"]
    s0 = min(VW / mw, VH / mh)   # o CapCut encaixa a mídia inteira no quadro (escala 1)
    ks = [k for k in range(len(v["samples"])) if v["start"] <= k / FPS < v["start"] + v["len"] - 1e-6] or [int(v["start"] * FPS)]
    series = {p: [] for p in TOL}
    for k in ks:
        smp = v["samples"][k]
        sh, _ = media_rect(v, smp, mw, mh)
        mt = v["mediaStart"] + (k / FPS - v["start"])
        series["KFTypeScaleX"].append((mt, sh / s0))
        series["KFTypePositionX"].append((mt, (smp["cx"] - VW / 2) / (VW / 2)))
        series["KFTypePositionY"].append((mt, (VH / 2 - smp["cy"]) / (VH / 2)))
        series["KFTypeRotation"].append((mt, smp["rot"]))
        series["KFTypeAlpha"].append((mt, smp["op"]))
    first = {p: pts[0][1] for p, pts in series.items()}
    kfs = {}
    for p, pts in series.items():
        if max(abs(x - pts[0][1]) for _, x in pts) > TOL[p]: kfs[p] = simplify(pts, TOL[p]); n_kf += len(kfs[p])
    # recorte: a parte visível (pais com overflow / clip-path) menor que a mídia dentro do quadro
    mid = v["samples"][ks[len(ks) // 2]]
    crop = None
    if abs(mid["rot"]) < 0.1:
        _, (x0, y0, x1, y1) = media_rect(v, mid, mw, mh)
        el = (mid["cx"] - mid["w"] / 2, mid["cy"] - mid["h"] / 2, mid["cx"] + mid["w"] / 2, mid["cy"] + mid["h"] / 2)
        c = mid["clip"]
        vx0, vy0, vx1, vy1 = max(el[0], c[0], 0), max(el[1], c[1], 0), min(el[2], c[2], VW), min(el[3], c[3], VH)
        if (vx0 > max(x0, 0) + 2 or vy0 > max(y0, 0) + 2 or vx1 < min(x1, VW) - 2 or vy1 < min(y1, VH) - 2) and vx1 > vx0 and vy1 > vy0:
            W, H = x1 - x0, y1 - y0
            crop = ((vx0 - x0) / W, (vy0 - y0) / H, (vx1 - x0) / W, (vy1 - y0) / H)
    if v["objectFit"] == "fill" and abs(mid["w"] / mw - mid["h"] / mh) > 0.01: avisos.append(f"{v['selector']}: object-fit fill (esticado) virou 'cover' no CapCut")
    if v["filter"] not in ("none", ""): avisos.append(f"{v['selector']}: filtro de cor ({v['filter']}) não foi levado — aplique um ajuste no CapCut")
    if v["curve"]: kfs["KFTypeVolume"] = [(v["mediaStart"] + t, g * gain) for t, g in v["curve"]]
    temp = temperatura(v["grading"], v["selector"]); n_temp += bool(temp)
    tr, k = take_lanes[v.get("rank", 0)].get(v["start"], v["start"] + v["len"])
    k += sum(len(take_lanes[r].tracks) for r in ranks if r < v.get("rank", 0))
    C.key("take:" + v["selector"])
    d.video(tr, d.media(v["path"], "video", has_audio=has_audio(v["path"]), w=mw, h=mh, crop=crop), v["mediaStart"], v["start"], v["len"], ri + k,
            round(v["vol"] * gain, 4), clip={"scale": first["KFTypeScaleX"], "x": first["KFTypePositionX"], "y": first["KFTypePositionY"],
                                             "rot": first["KFTypeRotation"], "alpha": first["KFTypeAlpha"]}, kfs=kfs, fade=(v["fadeIn"], v["fadeOut"]), temperature=temp)
ri += max(1, sum(len(l.tracks) for l in take_lanes.values()))
if FRONT:
    C.key("index:frente"); tr = d.track("video", True); d.video(tr, d.media(FRONT[0], FRONT[1], w=VW, h=VH), 0, 0, DUR, ri); ri += 1

scene_lanes = Lanes("video")
cap_lane = Lanes("video")
for h in sorted(hosts, key=lambda x: (bool(x["caption"]), x["start"])):   # cenas antes: a faixa da legenda fica por cima
    if h["id"] not in layers: continue
    f, kind = layers[h["id"]]
    ln = min(h["dur"], DUR - h["start"]) if kind == "photo" else min(h["dur"], C.probe_dur(f), DUR - h["start"])
    lane = cap_lane if h["caption"] else scene_lanes
    tr, k = lane.get(h["start"], h["start"] + ln)
    C.key("cena:" + h["id"])
    d.video(tr, d.media(f, kind, w=VW, h=VH), 0, h["start"], ln, ri + k + (20 if h["caption"] else 0))

def px(v):
    try: return float(str(v).replace("px", ""))
    except ValueError: return 0.0

text_lanes = Lanes("text", overlay=False)
n_txt = n_bg = 0
for h in hosts:
    for u in T.get(h["id"], {}).get("units", []):
        if u["kind"] not in EDIT or not u["text"].strip(): continue
        t0 = h["start"] + u["start"]; t1 = min(h["start"] + u["end"], h["start"] + h["dur"], DUR)
        if t1 - t0 < 0.05: continue
        cx, cy = u["box"]["x"] + u["box"]["w"] / 2, u["box"]["y"] + u["box"]["h"] / 2
        lh = u["lineHeight"]; fsz = max(r.get("size", 0) for r in u["runs"] if r["s"] != "\n")
        line_px = fsz * 1.219 if lh == "normal" else px(lh)
        letter_px = px(next((r["ls"] for r in u["runs"] if r.get("ls") and r["ls"] != "normal"), 0))
        e = u.get("entry") or {}
        anim = "Deslizar para cima" if e.get("dy", 0) > 12 else ("Pequeno salto" if abs(e.get("scale", 1) - 1) > .1 else "Fade-in")
        bg = u["bg"] if native_bg(u) else None
        n_bg += bool(bg)
        steps = u.get("colorSteps") or [{"t": u["start"], "runs": [r.get("color") for r in u["runs"]]}]
        steps = [s for s in steps if h["start"] + s["t"] < t1 - 0.05] or steps[:1]
        for si, st in enumerate(steps):
            a0 = t0 if si == 0 else h["start"] + st["t"]
            a1 = t1 if si == len(steps) - 1 else h["start"] + steps[si + 1]["t"]
            runs = [{"s": r["s"], "px": r.get("size"), "weight": r.get("weight", 500), "family": r.get("family", "*"),
                     "color": (st["runs"][i] if i < len(st["runs"]) and st["runs"][i] else r.get("color"))} for i, r in enumerate(u["runs"])]
            tr, _ = text_lanes.get(a0, a1)
            C.key(f'texto:{h["id"]}:{u["selector"]}:{si}')
            d.text(tr, a0, a1 - a0, runs, cx, cy, align=u["align"], anim_in=anim if si == 0 else None, anim_in_dur=.35,
                   shadow=C.shadow(u["shadow"], u.get("scale", 1)), letter_px=letter_px, line_px=line_px,
                   rotation=u.get("rot", 0) or 0, bg=bg)
            n_txt += 1

sfx_lanes = Lanes("audio", overlay=False)
for s in sorted(sfx, key=lambda x: x["start"]):
    tr, _ = sfx_lanes.get(s["start"], s["start"] + s["dur"] + .01)
    C.key("som:" + (s["id"] or os.path.basename(s["path"])))
    d.audio(tr, d.media(s["path"], "audio", library=s["library"]), s["start"], s["dur"], round(s["vol"] * gain, 4), src=s["src_start"], fade=s["fade"],
            kfs={"KFTypeVolume": [(s["src_start"] + t, g * gain) for t, g in s["curve"]]} if s["curve"] else None)

BASE = os.path.join(WORK, "base_" + re.sub(r'[<>:"/\\|?*]', "-", a.name) + ".json")   # última geração, para o --atualizar saber o que mudou
if a.atualizar:
    dst, rel = d.update(BASE, os.path.join(WORK, "copias"))
    print(json.dumps({"atualizacao": rel}, ensure_ascii=False, indent=1))
else:
    dst = d.save(cover_from=I["videos"][0]["path"] if I["videos"] else None)
with open(BASE, "w", encoding="utf-8") as f: json.dump(d.D, f, ensure_ascii=False)
units_all = [u for h in hosts for u in T.get(h["id"], {}).get("units", [])]
boxes_video = sorted({", ".join(u["bg"]["why"]) for u in units_all if u.get("bg") and not native_bg(u) and u["kind"] in EDIT})
for w in avisos: print("aviso:", w)
print(json.dumps({"projeto": dst, "midias": MEDIA, "takes": len(I["videos"]), "quadros_chave": n_kf,
                  "camada_atras": bool(BACK), "camada_frente": bool(FRONT), "camadas_de_cena": len(layers),
                  "textos_nativos": n_txt, "caixas_nativas": n_bg, "caixas_na_camada_de_video_por": boxes_video,
                  "textos_que_ficaram_no_video": sum(1 for u in units_all if u["kind"] not in EDIT), "sons": len(sfx), "sons_da_biblioteca_do_capcut": sum(bool(s["library"]) for s in sfx),
                  "curvas_de_volume": sum(bool(x["curve"]) for x in I["videos"] + sfx), "takes_com_temperatura": n_temp,
                  "ganho_volume_db": round(20 * math.log10(gain), 1), "fontes": {k: sorted(v) for k, v in manifest.items()}},
                 ensure_ascii=False, indent=1))
print("\nPronto. " + ("Abra o CapCut para ver o projeto atualizado." if a.atualizar else "Feche e abra o CapCut para o projeto aparecer na lista."))
