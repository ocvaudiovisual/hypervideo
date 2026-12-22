#!/usr/bin/env python3
# Mede os takes do index.html antes da entrega e aponta o que quem finaliza costuma consertar à mão. Imprime JSON:
#   voz_fraca  trecho de fala bem abaixo do resto, com o data-automation pronto para nivelar
#   sobra      silêncio antes da 1ª palavra, depois da última e pausas no meio do take
#   sem_fala   vãos da timeline em que a trilha pode subir
#   amarelado  take com luz quente, com o data-color-grading pronto para neutralizar
# Só mede, não muda o projeto. Já desconta volume, curva e cor aplicados: cole as sugestões e rode de novo, tem que sair limpo.
# A voz é a dos <video>; <audio> só entra se o id ou o arquivo tiver voz, fala, narra ou voice no nome (o resto é trilha e efeito).
# Uso: python medir_takes.py <projeto HyperFrames>   ·   python medir_takes.py --teste
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, re, sys, json, math, array, tempfile, subprocess
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from itertools import accumulate

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "capcut-editavel", "scripts"))
import capcut_lib as C   # skill irmã, vem no mesmo pacote

# limites calibrados contra o que um editor fez à mão no CapCut: 210 s de fala nivelada (achou 5 de 6 trechos, nenhum falso) e
# 372 takes de 7 vídeos (na cor concordou em 89%). shortcut: poucos projetos; recalibrar se errar muito em outro tipo de material
FRACA, FRACA_MIN, GANHO_MAX = 5, 0.4, 12   # dB abaixo da fala, duração em s, teto do reforço em dB
SOBRA, VAO = 0.4, 0.7   # s de silêncio; nas versões finais sobram de 0 a 2 por vídeo acima de 0,4 s
AMARELO, ACIMA = 1.15, 0.05   # vermelho/azul dos tons claros; e quanto passa da luz do próprio vídeo (todo quente = clima, não defeito)
RAMPA = 0.07     # s

def db(e): return 10 * math.log10(e + 1e-10)

class Index(HTMLParser):
    def __init__(self, html):
        super().__init__(); self.takes, self.dur = [], 0.0; self.feed(html)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("data-composition-id") == "main": self.dur = float(a["data-duration"])
        if a.get("src") and (tag == "video" or tag == "audio" and re.search("voz|fala|narra|voice", f'{a.get("id")} {a["src"]}', re.I)):
            self.takes.append({"take": "#" + a["id"] if a.get("id") else f"{tag} {len(self.takes) + 1}", "src": a["src"], "tag": tag,
                               "start": float(a.get("data-start") or 0), "dur": float(a.get("data-duration") or 0),
                               "media": float(a.get("data-media-start") or a.get("data-playback-start") or 0),
                               "vol": 0.0 if "muted" in a else float(a.get("data-volume") or 1),
                               "curva": a.get("data-automation"), "cor": a.get("data-color-grading")})

def rms10(*entrada):
    """energia do som a cada 10 ms; [] se o arquivo não tem áudio. entrada: argumentos do ffmpeg"""
    raw = subprocess.run(["ffmpeg", "-v", "error", *entrada, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True).stdout
    x = array.array("h", raw[:len(raw) // 320 * 320])
    return [sum(v * v for v in x[i:i + 160]) / 160 / 32768 ** 2 for i in range(0, len(x), 160)]

def corte_voz(e):
    """dB que separa a voz do silêncio. Acompanha o ruído do lugar: com limite fixo, sala barulhenta não tem pausa nenhuma"""
    d = sorted(map(db, e)); alto = d[len(d) * 95 // 100]; piso = max(d[len(d) * 5 // 100], alto - 40)
    return piso + 0.3 * (alto - piso)

def energia(t):
    """rms10 do take, já com o volume dele"""
    curva, out, k = C.volume_curve(t["curva"], t["vol"], t["dur"]) or [(0, t["vol"])], [], 0
    for i, e in enumerate(rms10("-ss", str(t["media"]), "-t", str(t["dur"]), "-i", t["path"])):
        s = i / 100
        while k + 1 < len(curva) and curva[k + 1][0] <= s: k += 1
        (t0, g0), (t1, g1) = curva[k], curva[min(k + 1, len(curva) - 1)]
        g = g0 + (g1 - g0) * (s - t0) / (t1 - t0) if t1 > t0 and s > t0 else g0
        out.append(e * g * g)
    return out

def media_movel(v, meia):
    """média de v numa janela de ±meia quadros"""
    ac = [0, *accumulate(v)]
    return [(ac[min(i + meia, len(v))] - ac[max(i - meia, 0)]) / (min(i + meia, len(v)) - max(i - meia, 0)) for i in range(len(v))]

def trechos(marcas, ponte=0):
    """[(início, fim)] das sequências verdadeiras, juntando as separadas por até <ponte> quadros"""
    out = []
    for i, m in enumerate(marcas):
        if not m: continue
        if out and i - out[-1][1] <= ponte: out[-1][1] = i + 1
        else: out.append([i, i + 1])
    return out

def voz(takes, dur):
    r = {"voz_fraca": [], "data-automation": {}, "sobra": [], "sem_fala": []}
    falas = [t for t in takes if t["vol"] > 0 and t.setdefault("e", energia(t))]
    if not falas: return r
    corte = corte_voz([e for t in falas for e in t["e"]])
    for t in falas:
        t["on"] = [db(e) > corte for e in t["e"]]
        som, qtd = media_movel([e * o for e, o in zip(t["e"], t["on"])], 25), media_movel(t["on"], 25)
        t["nivel"] = [db(s / q) if o and q >= 0.25 else None for s, q, o in zip(som, qtd, t["on"])]
    niveis = sorted(n for t in falas for n in t["nivel"] if n is not None)
    if not niveis: return r
    ref = niveis[len(niveis) // 2]; r["nivel_da_fala_db"] = round(ref, 1)
    fala = [False] * (math.ceil(dur * 100) + 1)
    for t in falas:
        n, curto = len(t["e"]), media_movel(t["e"], 5)
        at = lambda i: round(t["start"] + i / 100, 2)
        fracos = []
        for a, b in trechos([x is not None and x <= ref - FRACA for x in t["nivel"]], 30):
            if (b - a) / 100 < FRACA_MIN: continue
            lim_a, lim_b = max(0, a - 50, fracos[-1][1] if fracos else 0), min(n, b + 50)
            while a > lim_a and db(curto[a - 1]) < ref - FRACA: a -= 1   # a média alisa as bordas: abre até a fala normal
            while b < lim_b and db(curto[b]) < ref - FRACA: b += 1
            m = round(RAMPA * 100); som = t["e"][a + m:b - m]   # só o miolo: na borda já pode ter fala normal
            fracos.append((a, b, min(GANHO_MAX, round(ref - db(sum(som) / len(som))))))
        if fracos:
            r["voz_fraca"] += [{"take": t["take"], "inicio": at(a), "fim": at(b), "ganho_db": g} for a, b, g in fracos]
            if not t["curva"]:   # com curva já aplicada, some o ganho nela à mão
                pts = [] if fracos[0][0] == 0 else [(0, 1)]
                for a, b, g in fracos:
                    v, a, b = round(10 ** (g / 20), 2), a / 100, b / 100
                    pts += ([(a, 1), (a + RAMPA, v)] if a else [(0, v)]) + ([(b - RAMPA, v), (b, 1)] if b < n / 100 else [(b, v)])
                r["data-automation"][t["take"]] = json.dumps({"version": 1, "lanes": [{"target": "volume", "points": [{"t": round(x, 2), "v": y} for x, y in pts]}]})
        ditas = [x for x in trechos(t["on"], 5) if x[1] - x[0] >= 5]   # ignora estalo de menos de 50 ms
        if not ditas: continue
        vaos = [("antes da fala", 0, ditas[0][0]), *(("pausa", a[1], b[0]) for a, b in zip(ditas, ditas[1:])), ("depois da fala", ditas[-1][1], n)]
        r["sobra"] += [{"take": t["take"], "onde": onde, "inicio": at(a), "s": round((b - a) / 100, 2)} for onde, a, b in vaos if (b - a) / 100 >= SOBRA]
        for a, b in ditas:
            i = round(t["start"] * 100); fala[i + a:i + b] = [True] * len(fala[i + a:i + b])
    r["sem_fala"] = [[a / 100, b / 100] for a, b in trechos([not f for f in fala[:-1]]) if (b - a) / 100 >= VAO]
    return r

def vermelho_azul(t):
    """vermelho/azul dos tons claros e pouco saturados (parede, mesa, papel) no meio do take; None se quase não há"""
    px = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t["media"] + t["dur"] / 2), "-i", t["path"], "-frames:v", "1", "-vf", "scale=96:-2",
                         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    px = [px[i:i + 3] for i in range(0, len(px) - 2, 3)]
    claros = [p for p in px if 140 < max(p) < 246 and max(p) - min(p) < 0.4 * max(p)]
    return sum(p[0] for p in claros) / max(1, sum(p[2] for p in claros)) if len(claros) > 0.03 * len(px) else None

def cor(takes):
    k, out = C.CAL["temperature"]["ln_rb"], []
    with ThreadPoolExecutor(4) as ex: medidas = list(ex.map(vermelho_azul, takes))
    todas = sorted(rb for rb in medidas if rb)
    if not todas: return {"luz_do_video": None, "amarelado": []}
    luz = todas[len(todas) * 35 // 100]   # da imagem original, para não mudar quando as correções entram
    for t, rb in zip(takes, medidas):
        if not rb: continue
        rb *= math.exp(k * C.temperature(t["cor"])[0])
        if rb < max(AMARELO, luz + ACIMA): continue
        v = max(-1.0, -math.log(rb) / k)
        d = {"take": t["take"], "inicio": t["start"], "vermelho_azul": round(rb, 2), "temperature_capcut": round(v, 2)}
        if not t["cor"]:   # mesma resposta do controle de temperatura do CapCut: vermelho × (1 + 0,19v), azul × (1 - 0,4v)
            d["data-color-grading"] = json.dumps({"curves": {"red": [[0, 0], [1, round(1 + 0.19 * v, 3)]],
                "blue": [[0, 0], [0.4, round(0.4 - 0.16 * v, 3)], [0.75, round(min(1, 0.75 - 0.3 * v), 3)], [1, 1]]}})
        out.append(d)
    return {"luz_do_video": round(luz, 2), "amarelado": out}

def medir(projeto):
    ix = Index(open(os.path.join(projeto, "index.html"), encoding="utf-8").read())
    for t in ix.takes:
        t["path"] = os.path.join(projeto, t["src"])
        if not os.path.isfile(t["path"]): raise SystemExit(f"não achei {t['path']}")
        t["dur"] = t["dur"] or C.probe_dur(t["path"]) - t["media"]   # sem data-duration, toca até o fim do arquivo
    return {**voz(ix.takes, ix.dur), **cor([t for t in ix.takes if t["tag"] == "video"])}

def teste():
    """projeto sintético: voz com 1 s fraco (-10 dB) e 0,5 s de silêncio na frente; um take amarelo e um neutro"""
    with tempfile.TemporaryDirectory() as d:
        fala = "anoisesrc=d=6:c=pink:a=0.5:r=16000:s=1,volume='if(lt(t,0.5),0,if(between(t,3,4),0.316,1))':eval=frame"
        for nome, c, som in (("a", "0xD9C8A0", ["-f", "lavfi", "-i", fala, "-c:a", "pcm_s16le"]), ("b", "0xC8C8C8", [])):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={c}:s=192x108:d=6", *som, "-c:v", "ffv1", os.path.join(d, nome + ".mkv")], check=True)
        html = """<div data-composition-id="main" data-duration="8"><video id="a" src="a.mkv" data-start="0"%s></video>
                  <video id="b" src="b.mkv" data-start="6" data-duration="2" muted></video></div>"""
        def roda(extra):
            with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f: f.write(html % extra)
            return medir(d)
        r = roda("")
        f, = r["voz_fraca"]; y, = r["amarelado"]
        assert f["take"] == "#a" and abs(f["inicio"] - 3) < 0.15 and abs(f["fim"] - 4) < 0.15 and 9 <= f["ganho_db"] <= 11, f
        sobra, = r["sobra"]; assert sobra["onde"] == "antes da fala" and abs(sobra["s"] - 0.5) < 0.05, sobra
        assert r["sem_fala"] == [[6.0, 8.0]] and y["take"] == "#a" and 1.3 < y["vermelho_azul"] < 1.4, r
        r = roda(f""" data-automation='{r["data-automation"]["#a"]}' data-color-grading='{y["data-color-grading"]}'""")
        assert not r["voz_fraca"] and not r["amarelado"], r   # com as sugestões aplicadas, sai limpo
    print("ok")

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit("uso: python medir_takes.py <projeto HyperFrames> | --teste")
    if sys.argv[1] == "--teste": teste()
    else: print(json.dumps(medir(sys.argv[1]), ensure_ascii=False, indent=1))
