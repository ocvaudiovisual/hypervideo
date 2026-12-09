#!/usr/bin/env python3
# Confere se o computador tem tudo para a skill rodar e diz o que falta. Uso: python check.py  (sai com 1 se faltar algo)
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, sys, json, glob, shutil, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import capcut_lib as C

TESTED = ["9.9"]   # versões do CapCut em que a calibração e o formato foram conferidos


def run(verbose=True):
    rows, fatal = [], False
    def add(ok, item, info, fix="", critical=True):
        nonlocal fatal
        rows.append(("OK " if ok else ("ERRO" if critical else "AVISO"), item, info, "" if ok else fix))
        if not ok and critical: fatal = True

    add(sys.version_info >= (3, 9), "Python", sys.version.split()[0], "instale Python 3.9+ (python.org)")
    try:
        import fontTools; add(True, "fontTools", fontTools.version)
    except ImportError:
        add(False, "fontTools", "não instalado", "rode o instalador da skill ou: python -m pip install fonttools brotli")
    for exe, fix in (("node", "instale Node.js 18+ (nodejs.org)"), ("npx", "vem com o Node.js"),
                     ("ffmpeg", "Mac: brew install ffmpeg · Windows: winget install Gyan.FFmpeg"), ("ffprobe", "vem com o ffmpeg")):
        p = shutil.which(exe); add(bool(p), exe, p or "não encontrado", fix)
    if shutil.which("node"):
        try:
            env = json.loads(subprocess.check_output(["node", os.path.join(HERE, "hf_env.mjs")], text=True, stderr=subprocess.DEVNULL))
        except Exception as e:
            env = {"puppeteer": None, "chrome": None, "gsap": None, "chrome_erro": str(e)}
        fix = "rode uma vez dentro de um projeto: npx hyperframes render (baixa Chrome e dependências)"
        add(bool(env.get("puppeteer")), "HyperFrames (puppeteer-core)", env.get("puppeteer") or env.get("puppeteer_erro", "não encontrado"), fix)
        add(bool(env.get("chrome")), "HyperFrames (Chrome headless)", env.get("chrome") or env.get("chrome_erro", "não encontrado"), fix)
        add(bool(env.get("gsap")), "HyperFrames (GSAP)", env.get("gsap") or env.get("gsap_erro", "não encontrado"), fix)

    v = C.capcut_version()
    add(bool(v), "CapCut instalado", v or "não encontrado", "instale o CapCut desktop (capcut.com) e abra uma vez")
    if v and not any(v.startswith(t) for t in TESTED):
        add(False, "Versão do CapCut", f"{v} (testado em {', '.join(TESTED)})",
            "deve funcionar; se tamanhos/posições saírem diferentes, refaça a calibração (ver SKILL.md)", critical=False)
    d = C.drafts_dir()
    add(bool(d), "Pasta de projetos do CapCut", d or "não encontrada", "abra o CapCut e crie um projeto qualquer uma vez (ou defina CAPCUT_DRAFTS_DIR)")
    if d:
        add(os.access(d, os.W_OK), "Permissão de escrita", d, "dê permissão de escrita na pasta de projetos")
        # formato: projetos recentes precisam ser JSON aberto (algumas versões criptografam)
        recent = sorted(glob.glob(os.path.join(d, "*", "draft_info.json")) + glob.glob(os.path.join(d, "*", "draft_content.json")),
                        key=os.path.getmtime, reverse=True)[:3]
        if recent:
            readable = 0
            for f in recent:
                try: json.load(open(f, encoding="utf-8")); readable += 1
                except Exception: pass
            add(readable > 0, "Formato dos projetos", f"{readable}/{len(recent)} recentes em JSON aberto",
                "esta versão do CapCut grava projetos criptografados — a skill não consegue gerar projetos nela")
    add(True, "Pasta de fontes", C.fonts_dir())

    if verbose:
        w = max(len(r[1]) for r in rows)
        for st, item, info, fix in rows:
            print(f"[{st}] {item.ljust(w)}  {info}" + (f"\n       → {fix}" if fix else ""))
        print("\nTudo pronto." if not fatal else "\nFalta algo acima (ERRO).")
    return not fatal


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
