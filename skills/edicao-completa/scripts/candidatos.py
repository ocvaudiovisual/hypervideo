"""Lista candidatos a corte a partir da transcrição, para o Claude revisar.

Uso: python3 candidatos.py <prefixo>   (ex.: TRABALHO/IMG_4952)
       [--pausa 1.5]  pausa mínima em segundos (padrão 1.5)

Lê <prefixo>.frases.json e <prefixo>.silencios.json e imprime JSON com:
  pausas      -> silêncios longos (do áudio) e buracos entre frases
  repeticoes  -> frases vizinhas muito parecidas (retomadas / "vou falar de novo")
Os resultados são só sugestões: o Claude decide o que vira corte de verdade.
"""
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import argparse
import difflib
import json
import re


def norm(t):
    return re.sub(r"[^\w\s]", "", t.lower()).split()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefixo")
    ap.add_argument("--pausa", type=float, default=1.5)
    a = ap.parse_args()

    with open(f"{a.prefixo}.frases.json", encoding="utf-8") as f:
        frases = json.load(f)
    try:
        with open(f"{a.prefixo}.silencios.json", encoding="utf-8") as f:
            silencios = json.load(f)
    except FileNotFoundError:
        silencios = []

    pausas = [
        {"origem": "audio", **s} for s in silencios if s["duracao_s"] >= a.pausa
    ]
    for ant, prox in zip(frases, frases[1:]):
        gap = prox["inicio_s"] - ant["fim_s"]
        if gap >= a.pausa:
            pausas.append({
                "origem": "entre_frases", "inicio": ant["fim"], "fim": prox["inicio"],
                "inicio_s": ant["fim_s"], "fim_s": prox["inicio_s"],
                "duracao_s": round(gap, 2), "depois_da_frase": ant["id"],
            })
    pausas.sort(key=lambda p: p["inicio_s"])

    repeticoes = []
    for i, fr in enumerate(frases):
        for prox in frases[i + 1:i + 4]:
            a1, b1 = norm(fr["texto"]), norm(prox["texto"])
            if len(a1) < 3 or len(b1) < 3:
                continue
            r = difflib.SequenceMatcher(None, a1, b1).ratio()
            # mesmo início de frase também indica retomada
            mesmo_inicio = a1[:4] == b1[:4]
            if r >= 0.6 or mesmo_inicio:
                repeticoes.append({
                    "frase_a": fr["id"], "frase_b": prox["id"],
                    "semelhanca": round(r, 2), "mesmo_inicio": mesmo_inicio,
                    "a": fr["texto"], "b": prox["texto"],
                })

    print(json.dumps({"pausas": pausas, "repeticoes": repeticoes},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
