#!/usr/bin/env python3
# Mostra COMO as coisas se movem numa referência: acha os momentos de movimento (entrada, saída, transição) e grava uma folha com
# os quadros seguidos de cada um. A folha de contato do referencias.py mostra o visual; esta mostra a animação.
# Uso: python movimento.py referencia.mp4 --saida TRABALHO/referencias/<nome>_mov [--max 8] [--de 0 --ate 20]
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, json, argparse, subprocess

FPS, LW, LH = 30, 48, 48

def movimento(p, de=0.0, ate=None):
    """quanto a imagem muda de um quadro para o outro (0-255), a 30 quadros por segundo"""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(de), *(["-to", str(ate)] if ate else []), "-i", p, "-an", "-vf", f"fps={FPS},scale={LW}:{LH}:flags=area,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    n = LW * LH; q = [raw[i:i + n] for i in range(0, len(raw) - n + 1, n)]
    return [sum(abs(x - y) for x, y in zip(a, b)) / n for a, b in zip(q, q[1:])]

def momentos(d):
    """trechos em que a imagem muda bem mais que o normal do vídeo: [(1º quadro, último, pico, é corte seco?)]"""
    if not d: return []
    base = sorted(d)[len(d) // 2]; lim = max(1.0, base * 2.5); out = []; i = 0
    while i < len(d):
        if d[i] < lim: i += 1; continue
        j = i
        while j + 1 < len(d) and max(d[j + 1:j + 4]) >= lim: j += 1   # pausa de até 2 quadros é o mesmo movimento
        L = d[i:j + 1]; out.append((i, j + 1, max(L), len(L) <= 2)); i = j + 1
    return out

def main():
    ap = argparse.ArgumentParser(description="quadros seguidos de cada animação de uma referência")
    ap.add_argument("video"); ap.add_argument("--saida", required=True); ap.add_argument("--max", type=int, default=8)
    ap.add_argument("--de", type=float, default=0.0); ap.add_argument("--ate", type=float)
    a = ap.parse_args(); os.makedirs(a.saida, exist_ok=True)
    M = momentos(movimento(a.video, a.de, a.ate)); anim = [m for m in M if not m[3]]
    escolhidos = sorted(sorted(anim, key=lambda m: -m[2])[:a.max]); out = []
    for i, j, pico, _ in escolhidos:
        ini = max(0.0, a.de + i / FPS - 2 / FPS); n = min(24, j - i + 5); passo = max(1, -(-(j - i + 5) // 24))
        f = os.path.join(a.saida, f"{ini:07.2f}s.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(ini), "-i", a.video, "-frames:v", "1", "-vf", f"fps={FPS / passo},scale=200:-2,tile=8x{-(-n // 8)}:padding=3:nb_frames={n}", "-q:v", "3", f], check=True)
        out.append({"inicio_s": round(a.de + i / FPS, 2), "duracao_s": round((j - i) / FPS, 2), "forca": round(pico, 1), "quadros": f, "intervalo_ms": round(passo * 1000 / FPS)})
    print(json.dumps({"cortes_secos": sum(m[3] for m in M), "animacoes": len(anim), "duracao_media_s": round(sum(m[1] - m[0] for m in anim) / FPS / len(anim), 2) if anim else 0, "folhas": out}, ensure_ascii=False, indent=1))

if __name__ == "__main__": main()
