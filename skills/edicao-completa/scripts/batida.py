#!/usr/bin/env python3
# Acha a batida de uma música (andamento, tempos e compassos) e diz o que na edição está perto de um tempo mas fora dele.
# Uso: python batida.py musica.mp3 [--saida TRABALHO/batida.json] [--projeto TRABALHO/<id>]
#   --projeto lê o index.html: a música é o <audio> com o mesmo nome de arquivo; confere o início de cada take, cena e som.
# O começo do compasso é o palpite pelo grave mais forte: confira com o ouvido (--compasso 0..3 corrige).
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, re, json, html, math, array, argparse, subprocess

HOP = 100   # medições por segundo
SR = 11000

def ataques(p, ini=0.0, dur=None):
    """força dos ataques (subida de energia) por centésimo de segundo: (tudo, só o grave)"""
    corte = ["-ss", str(ini)] + (["-t", str(dur)] if dur else [])
    out = []
    for filtro in ("highpass=f=30", "lowpass=f=150"):
        raw = subprocess.run(["ffmpeg", "-v", "error", *corte, "-i", p, "-vn", "-af", filtro, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"], capture_output=True, check=True).stdout
        x = array.array("h", raw[:len(raw) // 2 * 2]); n = SR // HOP
        e = [math.log1p(sum(v * v for v in x[i:i + n]) / n) for i in range(0, len(x) - n + 1, n)]
        s = [max(0.0, b - a) for a, b in zip(e, e[1:])]
        topo = sorted(s)[int(len(s) * .995)] if s else 0
        out.append([min(v, topo) / (topo or 1) for v in s])
    return out

def batida(tudo, grave):
    """(segundos por tempo, 1º tempo, força): grade que mais coincide com os ataques; só para andamento constante"""
    o = [a + b for a, b in zip(tudo, grave)]; n = len(o)
    if n < 4 * HOP: raise SystemExit("música curta demais para medir a batida (mínimo 4 s)")
    media = sum(o) / n; c = [v - media for v in o]
    auto = lambda L: sum(x * y for x, y in zip(c, c[L:])) / (n - L)
    # preferência suave por ~120 BPM desfaz o empate entre o andamento, a metade e o dobro
    # somar 2, 4 e 8 tempos (compassos) desfaz a confusão com ritmo pontuado (1 tempo e meio)
    ciclo = lambda L: sum(max(auto(k * L + d) for d in range(-k // 2, k // 2 + 1)) for k in (1, 2, 4, 8) if (k * L + k) < n // 2)
    lags = {L: ciclo(L) * math.exp(-.5 * (math.log2(60 * HOP / L / 120) / .9) ** 2) for L in range(int(HOP * 60 / 200), int(HOP * 60 / 60) + 1)}
    L0 = max(lags, key=lags.get)
    suave = [o[max(0, i - 1)] * .5 + o[i] + o[min(n - 1, i + 1)] * .5 for i in range(n)]
    def pontos(per, fase):
        k = int((n - 1 - fase) / per) + 1
        return sum(suave[int(fase + j * per + .5)] for j in range(k) if fase + j * per + .5 < n) / k
    def melhor(pers, passo):
        return max((pontos(p, f * passo), p, f * passo) for p in pers for f in range(int(p / passo)))
    # refina em duas passadas: o erro de período acumula ao longo da música inteira
    fino = 1 / (n / L0)   # deslize de 1 centésimo no fim da música
    _, per, _ = melhor([L0 + d * max(fino, .02) for d in range(-int(1 / max(fino, .02)), int(1 / max(fino, .02)) + 1)], 2)
    forca, per, fase = melhor([per + d * fino / 3 for d in range(-4, 5)], .5)
    if per > HOP * 60 / 80:   # abaixo de 80 BPM costuma ser a metade do andamento: usa a grade dobrada
        per /= 2; fase %= per
    # o ataque medido é a subida entre dois centésimos: o som começa no segundo deles
    return per / HOP, (fase + 1) / HOP, forca / (sum(suave) / n or 1)

def compasso(grave, per, ini):
    """qual dos 4 tempos é o primeiro do compasso: o de grave mais forte"""
    s = [0.0] * 4; k = 0
    while True:
        i = round((ini + k * per) * HOP) - 1
        if i + 2 >= len(grave): break
        s[k % 4] += max(grave[max(0, i - 1):i + 3]); k += 1
    return max(range(4), key=lambda j: s[j])

def perto(t, tempos, dur):
    """(tempo mais próximo, diferença em s)"""
    b = min(tempos, key=lambda x: abs(x - t)); return b, t - b

def main():
    ap = argparse.ArgumentParser(description="batida da música e o que na edição está fora dela")
    ap.add_argument("musica"); ap.add_argument("--saida"); ap.add_argument("--projeto"); ap.add_argument("--compasso", type=int, choices=range(4))
    a = ap.parse_args()
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", a.musica]))
    tudo, grave = ataques(a.musica); per, ini, forca = batida(tudo, grave)
    pri = a.compasso if a.compasso is not None else compasso(grave, per, ini)
    tempos = [ini + k * per for k in range(int((dur - ini) / per) + 1)]
    r = {"bpm": round(60 / per, 2), "tempo_s": round(per, 4), "compasso_s": round(per * 4, 4), "primeiro_tempo_s": round(ini, 3),
         "primeiro_compasso_s": round(ini + pri * per, 3), "forca": round(forca, 2), "tempos": [round(t, 3) for t in tempos], "compassos": [round(t, 3) for t in tempos[pri::4]]}
    if a.saida: json.dump(r, open(a.saida, "w", encoding="utf-8"), indent=1)
    print(json.dumps({k: v for k, v in r.items() if k not in ("tempos", "compassos")}))
    if forca < 1.6: print("aviso: batida fraca ou andamento que muda: confira no ouvido antes de cortar por ela")
    if not a.projeto: return
    idx = open(os.path.join(a.projeto, "index.html"), encoding="utf-8").read()
    attrs = lambda tag: {k: html.unescape(v or w) for k, v, w in re.findall(r"""([\w-]+)=(?:"([^"]*)"|'([^']*)')""", tag)}
    tags = [(m.group(1), attrs(m.group(0))) for m in re.finditer(r"<(video|audio|div)\b[^>]*>", idx)]
    mus = next((h for t, h in tags if t == "audio" and os.path.basename(h.get("src", "")) == os.path.basename(a.musica)), None)
    if not mus: raise SystemExit(f"não achei <audio> com {os.path.basename(a.musica)} no index.html")
    m0, src0 = float(mus.get("data-start", 0)), float(mus.get("data-media-start") or mus.get("data-playback-start") or 0)
    fim = m0 + float(mus.get("data-duration") or dur - src0)
    grade = [m0 + t - src0 for t in tempos if m0 <= m0 + t - src0 <= fim]; fortes = {round(m0 + t - src0, 3) for t in tempos[pri::4]}
    n = fora = 0
    for t, h in tags:
        if h is mus or "data-start" not in h or h.get("data-composition-id") == "main" or not (t != "div" or "data-composition-src" in h): continue
        x = float(h["data-start"])
        if x <= 0 or not (m0 <= x <= fim): continue
        n += 1; b, d = perto(x, grade, per)
        if 1.5 / 30 < abs(d) <= per / 4: fora += 1; print(f'{x:7.2f}s  {h.get("id") or h.get("src")}: {abs(d) * 1000:.0f} ms {"depois" if d > 0 else "antes"} do tempo → {b:.3f}' + (" (começo de compasso)" if round(b, 3) in fortes else ""))
    print(f"{fora} de {n} entradas estão perto de um tempo mas fora dele")

if __name__ == "__main__": main()
