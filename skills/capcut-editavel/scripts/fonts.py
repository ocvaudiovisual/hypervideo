# Fontes para o CapCut: ele só usa fonte INSTALADA e, com fonte variável (ex.: as do Google Fonts), desenha tudo no peso
# mais fino. Este módulo descobre as famílias usadas nas composições, acha o arquivo (projeto → computador → Google Fonts),
# gera uma fonte ESTÁTICA por peso (fontTools) em ../fonts e instala na pasta de fontes do usuário.
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, re, sys, glob, json, shutil, urllib.request

SK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(SK, "fonts")
GENERIC = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-sans-serif", "ui-serif", "ui-monospace",
           "inherit", "initial", "unset", "-apple-system", "blinkmacsystemfont", "emoji", "math"}
WNAME = {100: "Thin", 200: "ExtraLight", 300: "Light", 400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold", 900: "Black"}
FALLBACK = "Montserrat"   # vem junto com a skill (licença OFL)


def families_in(proj):
    """{família: {pesos}} usadas no index.html e nas composições"""
    fams, weights = {}, {400, 700}
    files = [os.path.join(proj, "index.html")] + [f for f in glob.glob(os.path.join(proj, "compositions", "*.html")) if "__cc" not in f]
    for f in files:
        s = open(f, encoding="utf-8").read()
        for w in re.findall(r"font-weight\s*:\s*(\d{3})", s): weights.add(int(w))
        for w in re.findall(r"fontWeight\s*:\s*['\"]?(\d{3})", s): weights.add(int(w))
        for decl in re.findall(r"font-family\s*:\s*([^;}\n]+)", s):
            first = decl.split(",")[0].strip().strip("'\"").strip()
            if first and first.lower() not in GENERIC and not first.startswith("var("): fams.setdefault(first, set())
    for k in fams: fams[k] = set(weights)
    return fams


def _ft():
    try:
        from fontTools.ttLib import TTFont
        from fontTools.varLib import instancer
        return TTFont, instancer
    except ImportError:
        raise SystemExit("falta a biblioteca fontTools — rode o instalador da skill (install.sh / install.ps1) "
                         "ou: python -m pip install fonttools brotli")


def _font_dirs(proj):
    dirs = [CACHE, os.path.join(CACHE, "src"), proj]
    if sys.platform == "darwin":
        dirs += [os.path.expanduser("~/Library/Fonts"), "/Library/Fonts", "/System/Library/Fonts/Supplemental"]
    elif sys.platform.startswith("win"):
        dirs += [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts"), os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")]
    else:
        dirs += [os.path.expanduser("~/.local/share/fonts"), "/usr/share/fonts"]
    return dirs


def _index(proj):
    """[(arquivo, família, peso, itálico, variável, (min,max) do eixo wght)] — com cache em fonts/.index.json"""
    TTFont, _ = _ft()
    idx_p = os.path.join(CACHE, ".index.json")
    try: cache = json.load(open(idx_p, encoding="utf-8"))
    except Exception: cache = {}
    out = []
    for d in _font_dirs(proj):
        if not os.path.isdir(d): continue
        pats = ["**/*.ttf", "**/*.otf", "**/*.woff2", "**/*.woff"] if d == proj else ["*.ttf", "*.otf", "src/*.ttf"]
        for pat in pats:
            for f in glob.glob(os.path.join(d, pat), recursive=True):
                key = f"{f}|{os.path.getmtime(f)}"
                if key not in cache:
                    try:
                        t = TTFont(f, lazy=True, fontNumber=0)
                        n = t["name"]
                        fam = (n.getDebugName(16) or n.getDebugName(1) or "").strip()
                        sub = (n.getDebugName(17) or n.getDebugName(2) or "").lower()
                        wght = t["OS/2"].usWeightClass if "OS/2" in t else 400
                        ax = next(([a.minValue, a.maxValue] for a in t["fvar"].axes if a.axisTag == "wght"), None) if "fvar" in t else None
                        cache[key] = [fam, wght, "italic" in sub or "oblique" in sub, ax]
                    except Exception:
                        cache[key] = None
                if cache[key]: out.append((f, *cache[key]))
    os.makedirs(CACHE, exist_ok=True)
    json.dump(cache, open(idx_p, "w", encoding="utf-8"))
    return out


def _download_google(family):
    """baixa os .ttf da família do repositório público google/fonts (ofl/apache/ufl) para fonts/src"""
    slug = re.sub(r"[^a-z0-9]", "", family.lower())
    dst_dir = os.path.join(CACHE, "src"); os.makedirs(dst_dir, exist_ok=True)
    for lic in ("ofl", "apache", "ufl"):
        try:
            req = urllib.request.Request(f"https://api.github.com/repos/google/fonts/contents/{lic}/{slug}", headers={"User-Agent": "capcut-editavel"})
            items = json.load(urllib.request.urlopen(req, timeout=20))
        except Exception:
            continue
        got = []
        for it in items:
            if it["name"].endswith(".ttf") and "Italic" not in it["name"]:
                p = os.path.join(dst_dir, it["name"])
                if not os.path.exists(p): urllib.request.urlretrieve(it["download_url"], p)
                got.append(p)
        if got: return got
    return []


def _set_names(font, family, w):
    """nomes coerentes para cada peso virar um estilo separado na lista de fontes"""
    wn = WNAME.get(w, str(w)); n = font["name"]
    ribbi = w in (400, 700)
    fam1 = family if ribbi else f"{family} {wn}"
    sub2 = ("Bold" if w == 700 else "Regular") if ribbi else "Regular"
    ps = re.sub(r"[^A-Za-z0-9-]", "", f"{family}-{wn}")
    for pid, val in ((1, fam1), (2, sub2), (4, f"{family} {wn}"), (6, ps), (16, family), (17, wn)):
        n.setName(val, pid, 3, 1, 0x409); n.setName(val, pid, 1, 0, 0)
    font["OS/2"].usWeightClass = w
    for nid in (25,):   # variações sobrando
        n.removeNames(nameID=nid)


def _static(family, w, files):
    """garante fonts/<Família>-<Peso>.ttf estático; devolve o caminho ou None"""
    TTFont, instancer = _ft()
    out = os.path.join(CACHE, f"{re.sub(r'[^A-Za-z0-9]', '', family)}-{WNAME.get(w, str(w))}.ttf")
    if os.path.exists(out): return out
    upright = [x for x in files if not x[3]]
    stat = [x for x in upright if not x[4]]
    var = [x for x in upright if x[4]]
    exact = [x for x in stat if x[2] == w]
    if exact:
        if exact[0][0].lower().endswith((".ttf", ".otf")): shutil.copy2(exact[0][0], out)
        else: t = TTFont(exact[0][0]); t.flavor = None; t.save(out)   # woff/woff2 -> ttf
        return out
    if var:
        f, _, _, _, ax = var[0]   # (arquivo, família, peso, itálico, eixo wght)
        t = TTFont(f)
        t = instancer.instantiateVariableFont(t, {"wght": max(ax[0], min(ax[1], w))})
        _set_names(t, family, w); t.flavor = None; t.save(out); return out
    if stat:   # sem o peso exato e sem variável: o mais próximo
        best = min(stat, key=lambda x: abs(x[2] - w))
        t = TTFont(best[0]); t.flavor = None; _set_names(t, family, w); t.save(out); return out
    return None


def resolve(proj, install):
    """{família: {peso: caminho instalado}} + lista de avisos. install(caminho) -> True se instalou agora."""
    want = families_in(proj) or {FALLBACK: {400, 700}}
    idx = None; manifest, warns, new = {}, [], []
    for fam, ws in want.items():
        ok = {}
        for w in sorted(ws):
            cached = os.path.join(CACHE, f"{re.sub(r'[^A-Za-z0-9]', '', fam)}-{WNAME.get(w, str(w))}.ttf")
            if os.path.exists(cached): ok[w] = cached; continue
            if idx is None: idx = _index(proj)
            files = [x for x in idx if x[1].lower() == fam.lower()]
            if not files:
                got = _download_google(fam)
                if got: idx = _index(proj); files = [x for x in idx if x[1].lower() == fam.lower()]
            p = _static(fam, w, files) if files else None
            if p: ok[w] = p
        if not ok:
            warns.append(f"fonte '{fam}' não encontrada no computador nem no Google Fonts — usando {FALLBACK}")
            continue
        manifest[fam] = ok
    if not manifest or any(FALLBACK in w for w in warns):
        manifest.setdefault(FALLBACK, {w: os.path.join(CACHE, f"{FALLBACK}-{WNAME[w]}.ttf") for w in (400, 500, 600, 700, 800, 900)})
    # instala e devolve os caminhos instalados
    from capcut_lib import fonts_dir
    inst = {}
    for fam, ws in manifest.items():
        inst[fam] = {}
        for w, p in ws.items():
            if install(p): new.append(os.path.basename(p))
            inst[fam][w] = os.path.join(fonts_dir(), os.path.basename(p))
    return inst, warns, new
