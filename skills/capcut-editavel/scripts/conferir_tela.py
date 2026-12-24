#!/usr/bin/env python3
# Confere um projeto HyperFrames antes de entregar: texto fora da área segura da rede e texto difícil de ler.
#   · área segura: todo texto, em todos os quadros em que está parado. Medida no Reels (1080x1920); outras redes: --area
#   · leitura (com --video): letra coberta, sem contraste com o fundo ou com desenho da mesma cor encostado
#   · com --video grava também uma folha de quadros com a área desenhada, para olhar rosto, produto e ícones
# No HTML: data-principal="nome" confere também um elemento que não é texto; data-enfeite tira o elemento da conferência.
# Uso: python conferir_tela.py <projeto> [--video final.mp4] [--area topo,base,esquerda,direita,direita_botoes,y_botoes]
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, sys, re, json, html, argparse, subprocess

HERE = os.path.dirname(os.path.abspath(__file__)); SK = os.path.dirname(HERE)
try:
    import fontTools  # noqa: F401
except ImportError:
    venv_py = os.path.join(SK, ".venv", "Scripts" if os.name == "nt" else "bin", "python.exe" if os.name == "nt" else "python")
    if os.path.exists(venv_py) and os.path.abspath(sys.executable) != os.path.abspath(venv_py):
        sys.exit(subprocess.call([venv_py, os.path.abspath(__file__), *sys.argv[1:]]))
sys.path.insert(0, HERE)
import fonts as F

REELS = (250, 1500, 70, 1025, 887, 860)   # em 1080x1920: y do topo e da base, x da esquerda e da direita; abaixo de y=860 os botões tomam a direita
LIMITE = {"coberto": .06, "sem_contraste": .35, "mesma_cor": .08}

def problemas(it):
    """linhas de aviso de um item medido"""
    out = [f"{v} px fora {lado}" for v, lado in zip(it["fora"], ("à esquerda", "em cima", "à direita", "embaixo")) if v > 2]
    pior = {k: max((r[k] for r in it["leitura"]), default=0) for k in LIMITE}
    if pior["coberto"] > LIMITE["coberto"]: out.append(f"letra coberta ({pior['coberto']:.0%})")
    if pior["sem_contraste"] > LIMITE["sem_contraste"]: out.append(f"pouco contraste com o fundo ({pior['sem_contraste']:.0%} do contorno)")
    elif pior["mesma_cor"] > LIMITE["mesma_cor"]: out.append(f"desenho da mesma cor encostado na letra ({pior['mesma_cor']:.0%} do contorno)")
    return out

def main():
    ap = argparse.ArgumentParser(description="área segura e leitura dos textos de um projeto HyperFrames")
    ap.add_argument("project"); ap.add_argument("--video", help="MP4 final deste projeto: liga a conferência de leitura e a folha de quadros")
    ap.add_argument("--area", help="topo,base,esquerda,direita,direita_botoes,y_botoes em px do quadro do projeto (padrão: Reels)")
    a = ap.parse_args()
    proj = os.path.abspath(a.project); idx = open(os.path.join(proj, "index.html"), encoding="utf-8").read()
    attrs = lambda tag: {k: html.unescape(v or w) for k, v, w in re.findall(r"""([\w-]+)=(?:"([^"]*)"|'([^']*)')""", tag)}
    root = attrs(re.search(r'<div[^>]*data-composition-id="main"[^>]*>', idx).group(0))
    W, H = int(root.get("data-width", 1080)), int(root.get("data-height", 1920)); k = 1 if a.area else W / 1080   # --area já vem no tamanho do quadro
    vale = bool(a.area) or abs(W / H - 9 / 16) < .01
    z = [float(v) for v in a.area.split(",")] if a.area else REELS
    if len(z) != 6: ap.error("--area precisa de 6 números")
    area = {n: v * k for n, v in zip(("topo", "base", "esq", "dir", "dir_botoes", "y_botoes"), z)}; area["vale"] = vale
    work = os.path.join(proj, "capcut"); os.makedirs(work, exist_ok=True)
    man, warns, _ = F.resolve(proj, lambda p: False)   # só mede: usa o arquivo do cache, sem instalar nada
    fj, saida = os.path.join(work, "fontes_conferencia.json"), os.path.join(work, "conferencia.json")
    json.dump({f: {w: os.path.join(F.CACHE, os.path.basename(p)) for w, p in ws.items()} for f, ws in man.items()}, open(fj, "w", encoding="utf-8"), ensure_ascii=False)
    for w in warns: print("aviso:", w)
    comps = [attrs(m) for m in re.findall(r'<div[^>]*data-composition-src="[^"]+"[^>]*>', idx, re.S)]
    cmd = ["node", os.path.join(HERE, "conferir_tela.mjs"), proj, saida, "--size", f"{W}x{H}", "--fonts", fj, "--area", json.dumps(area)]
    if a.video:
        video = os.path.abspath(a.video)
        n, d = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", video], text=True).strip().strip(",").split("/")
        cmd += ["--video", video, "--fps", str(int(n) / int(d))]
    subprocess.run(cmd + [f'{c["data-composition-id"]}:{c["data-start"]}:{c["data-duration"]}' for c in comps], check=True)
    itens = json.load(open(saida, encoding="utf-8")); ruins = 0
    for it in sorted(itens, key=lambda i: i["de"]):
        p = problemas(it)
        if p: ruins += 1; print(f'{int(it["de"] // 60)}:{it["de"] % 60:05.2f}  [{it["comp"]}] "{(it["texto"] or it["nome"])[:50]}": ' + "; ".join(p))
    print(f"{ruins} de {len(itens)} itens para olhar" + ("" if vale else " (área segura não conferida: só há medida para 9:16; passe --area)") + ("" if a.video else " (leitura não conferida: passe --video)"))
    if a.video and vale:
        t, b, e, dr, db, yb = [round(v * k) for v in z]; folha = os.path.join(work, "area_segura.jpg"); dur = float(root["data-duration"])
        cor = f"color=lime:t={max(2, W // 216)}"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", f"fps={24 / dur},scale={W}:{H},drawbox=x={e}:y={t}:w={dr - e}:h={yb - t}:{cor},"
                        f"drawbox=x={e}:y={t}:w={db - e}:h={b - t}:{cor},scale=240:-2,tile=8x3:padding=4", "-frames:v", "1", "-q:v", "3", folha], check=True)
        print("folha para olhar rosto, produto e ícones:", folha)

if __name__ == "__main__": main()
