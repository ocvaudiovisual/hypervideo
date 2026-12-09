#!/usr/bin/env python3
# Confere (e, com --criar, cria) as pastas do projeto de vídeo e conta o que há em cada uma.
# Uso: python pastas.py [<pasta do projeto>] [--criar] [--json]
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, sys, json, argparse, unicodedata

PASTAS = {   # nome padrão → nomes antigos/alternativos aceitos (sem acento, maiúsculas)
    "BRUTOS": ["BRUTOS", "BRUTO", "RAW"],
    "REFERÊNCIAS VISUAIS": ["REFERENCIAS VISUAIS", "REFERENCIAS", "REFERENCES"],
    "IDENTIDADE VISUAL": ["IDENTIDADE VISUAL", "IDENTIDADE", "BRAND", "MARCA"],
    "TRABALHO": ["TRABALHO", "WORK"],
    "FINAL": ["FINAL", "EXPORT"],
}
LEIA = {
    "BRUTOS": "Coloque aqui os vídeos gravados (como saíram da câmera/celular). Pode ser mais de um.",
    "REFERÊNCIAS VISUAIS": "Coloque aqui vídeos, prints ou links (num .txt) de edições que você gosta e quer seguir: ritmo, legendas, letreiros, efeitos, música. Sem referência, a edição sai genérica.",
    "IDENTIDADE VISUAL": "Coloque aqui a marca: logo (PNG transparente ou SVG), manual da marca (PDF), arquivos de fonte (.ttf/.otf) e as cores (num .txt, ex.: #0A2540).",
    "TRABALHO": "Arquivos intermediários da edição (transcrição, plano, projeto HyperFrames). Não precisa mexer.",
    "FINAL": "Os vídeos prontos (MP4) aparecem aqui.",
}
TIPOS = {
    "video": (".mp4", ".mov", ".m4v", ".mkv", ".avi", ".mts", ".webm"),
    "imagem": (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".heic"),
    "fonte": (".ttf", ".otf", ".woff", ".woff2"),
    "documento": (".pdf", ".txt", ".md", ".docx", ".doc", ".pptx", ".key"),
    "audio": (".wav", ".mp3", ".m4a", ".aac"),
}


def norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper().strip()


def scan(path):
    cont = {k: 0 for k in TIPOS}; outros = 0
    for root, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
        for f in files:
            if f.startswith(".") or f == "LEIA-ME.txt": continue
            ext = os.path.splitext(f)[1].lower()
            k = next((k for k, e in TIPOS.items() if ext in e), None)
            if k: cont[k] += 1
            else: outros += 1
    cont = {k: v for k, v in cont.items() if v}
    if outros: cont["outros"] = outros
    return cont


ap = argparse.ArgumentParser()
ap.add_argument("projeto", nargs="?", default=os.getcwd())
ap.add_argument("--criar", action="store_true", help="criar as pastas que faltam (com um LEIA-ME.txt em cada)")
ap.add_argument("--json", action="store_true")
a = ap.parse_args()
P = os.path.abspath(a.projeto)
existentes = {norm(d): d for d in os.listdir(P) if os.path.isdir(os.path.join(P, d))}

out = {"projeto": P, "pastas": {}}
for padrao, alias in PASTAS.items():
    achada = next((existentes[n] for n in alias if n in existentes), None)
    if not achada and a.criar:
        os.makedirs(os.path.join(P, padrao)); achada = padrao
        with open(os.path.join(P, padrao, "LEIA-ME.txt"), "w", encoding="utf-8") as f: f.write(LEIA[padrao] + "\n")
    out["pastas"][padrao] = {"caminho": os.path.join(P, achada) if achada else None,
                             "conteudo": scan(os.path.join(P, achada)) if achada else None}
guia = next((os.path.join(P, c) for c in ("ESTILO.md", os.path.join("ESTILO", "ESTILO.md")) if os.path.isfile(os.path.join(P, c))), None)
out["guia_de_estilo"] = guia
prontos = []
for r, ds, fs in os.walk(P):
    ds[:] = [d for d in ds if not d.startswith(".") and d not in ("node_modules", "capcut")]
    if "index.html" in fs and os.path.isdir(os.path.join(r, "compositions")): prontos.append(os.path.relpath(r, P)); ds[:] = []
out["projeto_hyperframes_pronto"] = sorted(prontos)[:30]
falta = [k for k, v in out["pastas"].items() if not v["caminho"]]
vazias = [k for k, v in out["pastas"].items() if v["caminho"] and not v["conteudo"] and k in ("BRUTOS", "REFERÊNCIAS VISUAIS", "IDENTIDADE VISUAL")]
out["faltando"], out["vazias"] = falta, vazias

if a.json:
    print(json.dumps(out, ensure_ascii=False, indent=1))
else:
    for k, v in out["pastas"].items():
        c = v["conteudo"]
        print(f"[{'ok' if v['caminho'] else 'FALTA'}] {k:22}" + ("" if not v["caminho"] else (" vazia" if not c else " " + ", ".join(f"{n} {t}" for t, n in c.items()))))
    print("guia de estilo:", guia or "não tem")
    if out["projeto_hyperframes_pronto"]:
        print("projetos HyperFrames já prontos:", ", ".join(out["projeto_hyperframes_pronto"]))
