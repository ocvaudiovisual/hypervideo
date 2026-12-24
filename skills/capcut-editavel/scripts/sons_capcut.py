#!/usr/bin/env python3
# Efeitos sonoros da biblioteca do CapCut que este computador já baixou: lista e leva para o projeto. Só lê os projetos do CapCut.
# O CapCut não tem busca por fora: som novo o usuário põe uma vez em qualquer projeto do CapCut (Áudio > Efeitos sonoros) e salva.
# Uso: python sons_capcut.py [--busca whoosh] [--max-dur 3]                   lista: usos, duração, id, nome
#      python sons_capcut.py --usar <id ou nome> [...] --para "TRABALHO/<id>/assets/sfx"
# --usar copia o som e grava ao lado <arquivo>.capcut.json: com ele o conversor põe o som na timeline como efeito da biblioteca.
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, re, sys, glob, json, shutil, argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import capcut_lib as C

def sons(pasta):
    """{effect_id: [material, em quantos projetos aparece]} dos efeitos da biblioteca cujo arquivo ainda está no computador"""
    out = {}
    for p in glob.glob(os.path.join(glob.escape(pasta), "*")):
        for nome in ("draft_info.json", "draft_content.json"):
            try: mats = json.load(open(os.path.join(p, nome), encoding="utf-8"))["materials"].get("audios", [])
            except (OSError, ValueError, KeyError): continue   # projeto cifrado, de outra versão ou pela metade
            for i, m in {m.get("effect_id"): m for m in mats if m.get("type") == "sound" and m.get("effect_id")}.items():
                if os.path.isfile(m.get("path", "")): out.setdefault(i, [m, 0])[1] += 1
            break
    return out

def main():
    ap = argparse.ArgumentParser(description="sons da biblioteca do CapCut já baixados neste computador")
    ap.add_argument("--busca", default=""); ap.add_argument("--max-dur", type=float, default=1e9)
    ap.add_argument("--usar", nargs="+", metavar="ID_OU_NOME"); ap.add_argument("--para", help="pasta do projeto que recebe os sons")
    a = ap.parse_args()
    if a.usar and not a.para: ap.error("--usar precisa de --para")
    pasta = C.drafts_dir()
    if not pasta: raise SystemExit("pasta de projetos do CapCut não encontrada")
    S = sons(pasta)
    if not a.usar:
        L = sorted((x for x in S.values() if a.busca.lower() in x[0]["name"].lower() and x[0]["duration"] / 1e6 <= a.max_dur), key=lambda x: -x[1])
        for m, n in L: print(f'{n:3} projeto(s)  {m["duration"] / 1e6:6.2f}s  {m["effect_id"]}  {m["name"]}')
        print(f"{len(L)} sons"); return
    os.makedirs(a.para, exist_ok=True)
    for q in a.usar:
        achados = [S[q][0]] if q in S else [m for m, _ in S.values() if m["name"].lower() == q.lower()]
        if len(achados) != 1: raise SystemExit(f'"{q}": {len(achados)} sons com esse nome — use o id da lista')
        m = achados[0]
        dst = os.path.join(a.para, (re.sub(r"[^\w-]+", "-", m["name"], flags=re.A).strip("-") or "som") + f'-{m["effect_id"][-6:]}' + os.path.splitext(m["path"])[1])
        shutil.copy2(m["path"], dst); json.dump(m, open(dst + ".capcut.json", "w", encoding="utf-8"), ensure_ascii=False)
        print(dst)

if __name__ == "__main__": main()
