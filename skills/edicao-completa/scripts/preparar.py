#!/usr/bin/env python3
# Confere (e, com --instalar, instala) tudo o que a edição completa precisa, no Mac e no Windows.
# Uso: python preparar.py [--instalar] [--json] [--projeto <pasta>]
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, sys, json, glob, shutil, argparse, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SK = os.path.dirname(HERE)
SKILLS = os.path.dirname(SK)                      # ~/.claude/skills
WIN = os.name == "nt"
VENV = os.path.join(SK, ".venv")
VENV_PY = os.path.join(VENV, "Scripts" if WIN else "bin", "python.exe" if WIN else "python")
HOME = os.path.expanduser("~")
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", os.path.join(HOME, "whisper-models", "ggml-large-v3-turbo.bin"))

ap = argparse.ArgumentParser()
ap.add_argument("--instalar", action="store_true", help="instalar o que faltar (peça autorização ao usuário antes)")
ap.add_argument("--json", action="store_true")
ap.add_argument("--projeto", default=os.getcwd(), help="pasta do projeto de vídeo (para achar skills instaladas só nela)")
a = ap.parse_args()


def run(cmd, **kw):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=kw.pop("timeout", 600), shell=WIN and isinstance(cmd, str), **kw)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def npx(*args):
    return [shutil.which("npx") or "npx", "-y", *args]


def skill_dirs(name):
    """onde uma skill pode estar instalada: usuário (~/.claude/skills, ~/.agents/skills) ou só no projeto"""
    return [os.path.join(SKILLS, name), os.path.join(HOME, ".agents", "skills", name), os.path.join(a.projeto, ".claude", "skills", name)]


def has_skill(name):
    if any(os.path.isfile(os.path.join(d, "SKILL.md")) for d in skill_dirs(name)):
        return True
    # instalada como plugin do Claude Code (ex.: hyperframes@hyperframes)
    return bool(glob.glob(os.path.join(HOME, ".claude", "plugins", "cache", "*", "*", "*", "skills", name, "SKILL.md")))


def capcut_dir():
    return next((d for d in skill_dirs("capcut-editavel") if os.path.isfile(os.path.join(d, "SKILL.md"))), None)


def venv_py(d):
    return os.path.join(d, ".venv", "Scripts" if WIN else "bin", "python.exe" if WIN else "python")


def capcut_libs_ok():
    d = capcut_dir()
    return bool(d) and os.path.exists(venv_py(d)) and run([venv_py(d), "-c", "import fontTools, brotli"]).returncode == 0


def install_capcut_libs():
    """ambiente do conversor do CapCut: fontTools + brotli (qualquer Python 3.9+)"""
    d = capcut_dir()
    if not d:
        return False, "skill capcut-editavel não encontrada"
    r = run([sys.executable, "-m", "venv", os.path.join(d, ".venv")])
    if r.returncode != 0:
        return False, r.stderr[-400:]
    r = run([venv_py(d), "-m", "pip", "install", "-q", "-r", os.path.join(d, "requirements.txt")], timeout=900)
    return r.returncode == 0, (r.stderr or r.stdout)[-400:]


def pkg_hint(mac, win):
    return mac if not WIN else win


def find_py_for_whisper():
    """o faster-whisper ainda não tem pacotes prontos para Python 3.14+: procura um 3.10–3.13"""
    cands = []
    if WIN and shutil.which("py"):
        cands += [["py", f"-3.{m}"] for m in (12, 11, 13, 10)]
    cands += [[p] for p in (shutil.which(f"python3.{m}") for m in (12, 11, 13, 10)) if p]
    cands += [[sys.executable]]
    for c in cands:
        r = run([*c, "-c", "import sys;print(sys.version_info[:2] >= (3,10) and sys.version_info[:2] <= (3,13))"])
        if r.returncode == 0 and r.stdout.strip() == "True":
            return c
    return None


def whisper_ok():
    if shutil.which("whisper-cli") and os.path.isfile(WHISPER_MODEL):
        return "whisper.cpp"
    if os.path.exists(VENV_PY) and run([VENV_PY, "-c", "import faster_whisper"]).returncode == 0:
        return "faster-whisper"
    return None


def install_whisper():
    py = find_py_for_whisper()
    if py:
        r = run([*py, "-m", "venv", VENV])
    elif shutil.which("uv"):
        r = run(["uv", "venv", "--python", "3.12", VENV])
    else:
        return False, "precisa de Python 3.10 a 3.13 (python.org) ou do uv (docs.astral.sh/uv) para a transcrição"
    if r.returncode != 0:
        return False, r.stderr[-400:]
    r = run([VENV_PY, "-m", "pip", "install", "-q", "--upgrade", "pip"], timeout=900)
    r = run([VENV_PY, "-m", "pip", "install", "-q", "faster-whisper", "fonttools"], timeout=1800)
    return r.returncode == 0, (r.stderr or r.stdout)[-400:]


def hf_browser_ok():
    return shutil.which("npx") and run(npx("hyperframes", "browser", "path"), timeout=300).returncode == 0


# nome, como conferir, como instalar (comando ou função) ou só a dica, obrigatório?
ITEMS = [
    ("ffmpeg e ffprobe", lambda: bool(shutil.which("ffmpeg") and shutil.which("ffprobe")),
     pkg_hint(["brew", "install", "ffmpeg"], ["winget", "install", "-e", "--id", "Gyan.FFmpeg"]), True),
    ("Node.js (npx)", lambda: bool(shutil.which("node") and shutil.which("npx")),
     pkg_hint(["brew", "install", "node"], ["winget", "install", "-e", "--id", "OpenJS.NodeJS.LTS"]), True),
    ("Skills do HyperFrames (edição)", lambda: has_skill("hyperframes"),
     npx("skills", "add", "heygen-com/hyperframes", "-g", "-a", "claude-code", "-s", "*", "-y"), True),
    ("Chrome do HyperFrames (render)", hf_browser_ok, npx("hyperframes", "browser", "ensure"), True),
    ("Skills de som real (real-sound + earshot)", lambda: has_skill("real-sound") and has_skill("earshot"),
     npx("skills", "add", "leonxlnx/earshot", "-g", "-a", "claude-code", "-s", "*", "-y"), True),
    ("Transcrição (Whisper)", lambda: bool(whisper_ok()), install_whisper, True),
    ("Skill capcut-editavel (envio ao CapCut)", lambda: has_skill("capcut-editavel"),
     "vem no mesmo pacote desta skill: instale o pacote de novo", True),
    ("Bibliotecas do conversor do CapCut (fontTools)", capcut_libs_ok, install_capcut_libs, True),
]


def check_all():
    return [(n, bool(f()), inst, req) for n, f, inst, req in ITEMS]


res = check_all()
if a.instalar:
    for n, ok, inst, req in res:
        if ok:
            continue
        print(f"instalando: {n} ...", flush=True)
        if callable(inst):
            good, msg = inst()
        elif isinstance(inst, list):
            if not shutil.which(inst[0]) and inst[0] not in ("npx",):
                good, msg = False, f"não achei '{inst[0]}' — instale à mão: {' '.join(inst[1:])}"
            else:
                r = run(inst, timeout=1800); good, msg = r.returncode == 0, (r.stderr or r.stdout)[-400:]
        else:
            good, msg = False, inst
        print(("  ok" if good else "  FALHOU: " + msg.strip()), flush=True)
    res = check_all()

capcut = None
cd = capcut_dir()
if cd:
    capcut = run([venv_py(cd) if os.path.exists(venv_py(cd)) else sys.executable, os.path.join(cd, "scripts", "check.py")], timeout=600).returncode == 0

out = {"itens": [{"nome": n, "ok": ok, "obrigatorio": req,
                  "como_instalar": (" ".join(inst) if isinstance(inst, list) else ("automático" if callable(inst) else inst))}
                 for n, ok, inst, req in res],
       "transcricao_motor": whisper_ok(), "capcut_pronto": capcut,
       "tudo_ok": all(ok for _, ok, _, req in res if req)}
if a.json:
    print(json.dumps(out, ensure_ascii=False, indent=1))
else:
    for i in out["itens"]:
        print(f"[{'ok' if i['ok'] else 'FALTA'}] {i['nome']}" + ("" if i["ok"] else f"  → {i['como_instalar']}"))
    print(f"[{'ok' if capcut else ('FALTA' if capcut is False else '?')}] CapCut e conversor"
          + ("" if capcut else "  → rode capcut-editavel/scripts/check.py para ver o detalhe"))
    print("\nTudo pronto." if out["tudo_ok"] else "\nFalta instalar itens acima (rode com --instalar, depois de o usuário autorizar).")
    if a.instalar:
        print("Se skills novas não aparecerem, reinicie o Claude Code.")
sys.exit(0 if out["tudo_ok"] else 1)
