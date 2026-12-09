#!/usr/bin/env python3
# Resume a pasta REFERÊNCIAS VISUAIS para o Claude "assistir": para cada vídeo, formato, duração,
# trocas de plano por minuto (aproximado: transições animadas contam menos), volume, e uma folha de contato (12 quadros) em TRABALHO/referencias/<nome>.jpg.
# Uso: python referencias.py "<pasta REFERÊNCIAS VISUAIS>" --saida "<TRABALHO>/referencias"
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, re, json, argparse, subprocess

VID = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")
IMG = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".heic")


def probe(p):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height:stream_side_data=rotation",
                                   "-of", "json", p], capture_output=True, text=True).stdout or "{}")
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
    w, h = v.get("width", 0), v.get("height", 0)
    if any(abs(int(sd.get("rotation", 0))) in (90, 270) for sd in v.get("side_data_list", [])): w, h = h, w
    return float(j.get("format", {}).get("duration", 0) or 0), w, h, any(s.get("codec_type") == "audio" for s in j.get("streams", []))


def formato(w, h):
    if not w or not h: return "?"
    r = w / h
    return "vertical 9:16" if r < 0.6 else "vertical 4:5" if r < 0.9 else "quadrado 1:1" if r < 1.1 else "horizontal 16:9" if r > 1.6 else f"{w}x{h}"


ap = argparse.ArgumentParser()
ap.add_argument("pasta")
ap.add_argument("--saida", required=True)
a = ap.parse_args()
os.makedirs(a.saida, exist_ok=True)
lista = []
for root, _, files in os.walk(a.pasta):
    for f in sorted(files):
        p = os.path.join(root, f); ext = os.path.splitext(f)[1].lower(); nome = os.path.splitext(f)[0]
        if ext in IMG:
            lista.append({"arquivo": os.path.relpath(p, a.pasta), "tipo": "imagem", "ver": p})
        elif ext == ".txt" and f != "LEIA-ME.txt":
            links = re.findall(r"https?://\S+", open(p, encoding="utf-8", errors="ignore").read())
            if links: lista.append({"arquivo": os.path.relpath(p, a.pasta), "tipo": "links", "links": links[:30]})
        elif ext in VID:
            dur, w, h, aud = probe(p)
            if dur <= 0: continue
            log = subprocess.run(["ffmpeg", "-hide_banner", "-i", p, "-vf", "fps=5,scale=320:-2,select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"],
                                 capture_output=True, text=True).stderr
            cortes = len(re.findall(r"pts_time:", log))
            folha = os.path.join(a.saida, nome + ".jpg")
            passo = max(dur / 12, 0.1)
            cols, tw = (6, 180) if h > w else (4, 320)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", p, "-vf", f"fps=1/{passo},scale={tw}:-2,tile={cols}x{12 // cols}:padding=4",
                            "-frames:v", "1", "-q:v", "4", folha], check=False)
            item = {"arquivo": os.path.relpath(p, a.pasta), "tipo": "video", "formato": formato(w, h), "resolucao": f"{w}x{h}",
                    "duracao_s": round(dur, 1), "cortes": cortes, "cortes_por_minuto": round(cortes / dur * 60, 1),
                    "duracao_media_do_plano_s": round(dur / (cortes + 1), 2), "tem_audio": aud,
                    "folha_de_contato": folha if os.path.exists(folha) else None}
            if aud:
                lj = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-vn", "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                                    capture_output=True, text=True).stderr
                m = re.search(r'"input_i"\s*:\s*"([-\d.]+)"', lj)
                if m: item["loudness_lufs"] = float(m.group(1))
            lista.append(item)
json.dump(lista, open(os.path.join(a.saida, "referencias.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps(lista, ensure_ascii=False, indent=1))
