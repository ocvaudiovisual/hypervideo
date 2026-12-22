# Ajusta o tamanho dos textos de um projeto do CapCut já existente, sem recriar nada.
# Uso (com o CapCut FECHADO):
#   python3 ajustar_textos.py "<nome do projeto>" --fator 0.68 [--legenda 5]
#   --fator   multiplica o tamanho de todos os textos (exceto legendas, se --legenda for dado)
#   --legenda tamanho fixo para as legendas (os textos com a fonte e o tamanho mais comuns do projeto)
# Guarda o original em .bak-ajuste (só na 1ª vez). Atenção: rodar de novo aplica o fator outra vez (relativo ao estado atual).
import json, os, sys, shutil, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from capcut_lib import drafts_dir
DRAFTS = drafts_dir()

ap = argparse.ArgumentParser()
ap.add_argument('nome'); ap.add_argument('--fator', type=float, default=1.0); ap.add_argument('--legenda', type=float)
a = ap.parse_args()
D = os.path.join(DRAFTS, a.nome)
assert os.path.isdir(D), D
assert not os.path.exists(os.path.join(D, '.locked')), 'feche o projeto no CapCut antes'

def fam(m): return os.path.basename(m.get('font_path', '')).lower()

import glob
# CapCut 10 guarda a timeline em Timelines/<id>/ e copia de lá ao abrir: corrigir as duas
for p in [os.path.join(D, f) for f in ('draft_info.json', 'draft_content.json')] + glob.glob(os.path.join(D, 'Timelines', '*', 'draft_*.json')):
    if not os.path.exists(p): continue
    f = os.path.relpath(p, D)
    if not os.path.exists(p + '.bak-ajuste'): shutil.copy(p, p + '.bak-ajuste')   # guarda só o original
    j = json.load(open(p, encoding='utf-8')); T = j['materials']['texts']
    # legenda = combinação (fonte, tamanho) mais frequente: centenas de linhas iguais
    leg = collections.Counter((fam(m), round(m['font_size'], 2)) for m in T).most_common(1)[0][0]
    n = 0
    for m in T:
        is_leg = a.legenda is not None and fam(m) == leg[0] and (abs(m["font_size"] - leg[1]) < .02 or abs(m["font_size"] - a.legenda) < .02)
        new = (lambda s: a.legenda) if is_leg else (lambda s: round(s * a.fator, 3))
        m['font_size'] = new(m['font_size'])
        c = json.loads(m['content'])
        for st in c.get('styles', []):
            if 'size' in st: st['size'] = new(st['size'])
        m['content'] = json.dumps(c, ensure_ascii=False); n += 1
    json.dump(j, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f, n, 'textos; legenda =', leg)
