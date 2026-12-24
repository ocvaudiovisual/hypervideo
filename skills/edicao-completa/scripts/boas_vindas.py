"""Página de obrigado do HyperVideo: abre no navegador uma única vez, só com o sim da pessoa.

O endereço leva o idioma e a hora, mais nada. A página agradece e soma um uso (sem nome, e-mail ou dado do projeto).

  python boas_vindas.py               diz se ainda falta perguntar
  python boas_vindas.py --abrir pt    a pessoa deixou (pt, en ou es)
  python boas_vindas.py --nao         a pessoa não quis: não perguntar de novo
"""
import argparse, time, webbrowser
from pathlib import Path

SITE = "https://felipealmeidavb.com"
# fora da pasta do plugin, que é trocada a cada atualização
MARCA = Path.home() / ".hypervideo" / "boas_vindas"


def endereco(idioma, agora):
    return f"{SITE}{'' if idioma == 'pt' else '/' + idioma}/hypervideo/obrigado?t={int(agora)}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--abrir", choices=["pt", "en", "es"])
    g.add_argument("--nao", action="store_true")
    a = ap.parse_args()
    if MARCA.exists():
        print("ja_perguntado")
    elif not (a.abrir or a.nao):
        print("perguntar")
    else:
        # a marca vem antes: se o navegador falhar, a pessoa não é perguntada outra vez
        MARCA.parent.mkdir(parents=True, exist_ok=True)
        MARCA.write_text(a.abrir or "nao", encoding="utf-8")
        if a.nao:
            print("ok, sem abrir")
        else:
            print("aberta" if webbrowser.open(endereco(a.abrir, time.time())) else "nao_abriu: siga sem ela")
