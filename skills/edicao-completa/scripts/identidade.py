#!/usr/bin/env python3
# Lê a pasta IDENTIDADE VISUAL: cores principais de cada imagem/logo, cores escritas em textos/SVG,
# fontes (família e peso) e documentos. Grava TRABALHO/identidade.json para montar o guia de estilo.
# Uso: python identidade.py "<pasta IDENTIDADE VISUAL>" [--saida TRABALHO/identidade.json]
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, re, sys, json, argparse, subprocess
from collections import Counter

IMG = (".png", ".jpg", ".jpeg", ".webp", ".gif")
FONT = (".ttf", ".otf", ".woff", ".woff2")
TXT = (".txt", ".md", ".css", ".json", ".svg")
DOC = (".pdf", ".docx", ".doc", ".pptx", ".key")
HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def cores_da_imagem(p, n=6):
    """cores que mais aparecem (ignora transparente); agrupa tons parecidos"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-frames:v", "1", "-vf", "scale=96:96:force_original_aspect_ratio=decrease:flags=area,format=rgba",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    c, total, alpha = Counter(), 0, False
    for i in range(0, len(raw) - 3, 4):
        r, g, b, al = raw[i:i + 4]
        if al < 128: alpha = True; continue
        c[(r // 24, g // 24, b // 24)] += 1; total += 1
    out = []
    for (r, g, b), k in c.most_common(n * 3):
        rgb = (min(255, r * 24 + 12), min(255, g * 24 + 12), min(255, b * 24 + 12))
        if any(sum(abs(x - y) for x, y in zip(rgb, o["rgb"])) < 60 for o in out): continue
        out.append({"hex": "#%02X%02X%02X" % rgb, "rgb": rgb, "parcela": round(k / max(total, 1), 3)})
        if len(out) == n: break
    for o in out: o.pop("rgb")
    return out, alpha


def fonte(p):
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(p, lazy=True, fontNumber=0)
        nm = f["name"]
        fam = nm.getBestFamilyName() or os.path.splitext(os.path.basename(p))[0]
        sub = nm.getBestSubFamilyName() or ""
        w = f["OS/2"].usWeightClass if "OS/2" in f else None
        return {"familia": fam, "estilo": sub, "peso": w, "variavel": "fvar" in f}
    except Exception:
        return {"familia": os.path.splitext(os.path.basename(p))[0], "estilo": "", "peso": None, "variavel": None}


ap = argparse.ArgumentParser()
ap.add_argument("pasta")
ap.add_argument("--saida")
a = ap.parse_args()
P = os.path.abspath(a.pasta)
res = {"pasta": P, "logos_e_imagens": [], "fontes": [], "cores_em_textos": [], "documentos": [], "textos": []}
hexes = Counter()
for root, _, files in os.walk(P):
    for f in sorted(files):
        if f.startswith(".") or f == "LEIA-ME.txt": continue
        p = os.path.join(root, f); rel = os.path.relpath(p, P); ext = os.path.splitext(f)[1].lower()
        if ext in IMG:
            cores, alpha = cores_da_imagem(p)
            res["logos_e_imagens"].append({"arquivo": rel, "transparente": alpha, "provavel_logo": alpha or "logo" in f.lower() or "marca" in f.lower(), "cores": cores})
        elif ext in FONT:
            res["fontes"].append({"arquivo": rel, **fonte(p)})
        elif ext in TXT:
            t = open(p, encoding="utf-8", errors="ignore").read()
            hexes.update(h.upper() for h in HEX.findall(t))
            if ext == ".svg":
                res["logos_e_imagens"].append({"arquivo": rel, "transparente": True, "provavel_logo": True, "cores": []})
            else:
                res["textos"].append({"arquivo": rel, "inicio": t[:1500]})
        elif ext in DOC:
            res["documentos"].append({"arquivo": rel, "tamanho_kb": os.path.getsize(p) // 1024})
res["cores_em_textos"] = [h for h, _ in hexes.most_common(12)]
res["familias"] = sorted({f["familia"] for f in res["fontes"]})

if a.saida:
    os.makedirs(os.path.dirname(os.path.abspath(a.saida)), exist_ok=True)
    json.dump(res, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: (v if k != "textos" else [t["arquivo"] for t in v]) for k, v in res.items()}, ensure_ascii=False, indent=1))
