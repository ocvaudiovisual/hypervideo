# Corte dinâmico de falas: tira muletas ("éee" alongado, "né?", "ãh", "hum"), gaguejos/repetições,
# falsos começos e respiros >= 0,2 s — o que um editor faria à mão.
# Regras tiradas dos cortes que um editor fez à mão:
#   - "é" verbo (curto, colado nas palavras) FICA; "éee" de hesitação (alongado >= 0,30 s ou escrito com reticências) SAI
#   - "né?", "ãh", "hum", "tá", "aí"/"e aí" de hesitação SAEM
#   - gaguejo ("eu... eu... eu consegui", "uma uma") -> fica só a última repetição
#   - autocorreção com outra palavra ("na terça, na quarta") o script NÃO pega: confira no texto
#   - conector solto no começo da fala ("Então,", "E aí", "Finalizando,", "Bom,") SAI
#   - nunca cortar a última palavra da frase; o fim da fala vai até o fim da palavra + 0,1 s
# Uso:  python limpar_falas.py <video> <ini> <fim> [<ini> <fim> ...] [--json saida.json]   ·   python limpar_falas.py --teste
# Saída: trechos a manter [[a, b], ...] em segundos do arquivo, e o log do que saiu.
# Precisa do pacote mlx-whisper (Mac com chip Apple) — o transcritor com prompt de muletas faz o Whisper ESCREVER os "éee".
import sys, json, re, subprocess
import numpy as np

SR = 16000
FILLER = re.compile(r'^(é+|e+|ã+h*|a+h+|hum+|hm+|uh+|n[ée]\??|tá|ah+|eh+|ãã+)$', re.I)
STARTERS = {'então', 'finalizando', 'bom', 'aí', 'e'}
PROMPT = 'Ééé... hum... né? ãh... é... então... eu, eu consegui...'

def audio(path, a, b):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(a), '-t', str(b - a), '-i', path, '-vn', '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)

def norm(w): return re.sub(r'[^\wà-ú]', '', w.lower())

def words(path, a, b):
    import mlx_whisper
    x = audio(path, a, b)
    r = mlx_whisper.transcribe(x, path_or_hf_repo='mlx-community/whisper-large-v3-turbo', language='pt', initial_prompt=PROMPT,
                               word_timestamps=True, condition_on_previous_text=False)
    return [{'w': w['word'].strip(), 'a': a + w['start'], 'b': a + w['end']} for s in r['segments'] for w in s.get('words', [])], x

def voice(x):
    """por quadro de 10 ms: tem voz?"""
    n = len(x) // 160
    db = 20 * np.log10(np.sqrt((x[:n * 160].reshape(n, 160) ** 2).mean(1) + 1e-12))
    fl, sp = np.percentile(db, 10), np.percentile(db, 70); thr = fl + .25 * (sp - fl)
    return np.convolve(db, np.ones(5) / 5, 'same') > thr

def silences(loud, a, min_gap=.2):
    n, out, i = len(loud), [], 0
    while i < n:
        j = i
        while j < n and loud[j] == loud[i]: j += 1
        if not loud[i] and (j - i) / 100 >= min_gap and i > 0 and j < n: out.append((a + i / 100 + .08, a + j / 100 - .08))
        i = j
    return out

def drops(ws):
    """índices das palavras que saem."""
    out = set(); n = len(ws)
    for k, w in enumerate(ws):
        t = norm(w['w']); d = w['b'] - w['a']
        if FILLER.match(t):
            if t in ('é', 'e', 'eh'):   # verbo/conjunção curtos ficam; só sai o alongado ("éee") ou com reticências
                if d >= .30 or w['w'].endswith('...'): out.add(k)
            else: out.add(k)
        if t in ('né', 'tá') or w['w'].endswith('né?'): out.add(k)
        if k + 1 < n and t and t == norm(ws[k + 1]['w']): out.add(k)                       # gaguejo
        if k + 3 < n and t and (t, norm(ws[k + 1]['w'])) == (norm(ws[k + 2]['w']), norm(ws[k + 3]['w'])): out |= {k, k + 1}  # bigrama repetido
    k = 0
    while k < n and (k in out or norm(ws[k]['w']) in STARTERS):                               # conector solto no início
        out.add(k); k += 1
    return out

def limpar(path, ranges):
    keep, log = [], []
    for a, b in ranges:
        ws, x = words(path, a, b)
        dr = drops(ws); loud = voice(x)
        cut = [(ws[k]['a'] - .02, ws[k]['b'] + .02) for k in sorted(dr)] + silences(loud, a)
        log += [ws[k]['w'] for k in sorted(dr)]
        kept = ws and [w for k, w in enumerate(ws) if k not in dr]
        lo = kept[0]['a'] - .05 if kept else a; hi = min(b, kept[-1]['b'] + .1) if kept else b
        for p, q in ((a, ws[0]['a']), (ws[-1]['b'], b)) if ws else ():   # o Whisper às vezes pula o começo ou o fim da fala
            if loud[int((p - a) * 100):int((q - a) * 100)].sum() >= 50:
                lo, hi = (a, hi) if p == a else (lo, b)
                print(f'aviso: voz sem texto de {p:.2f} a {q:.2f} s: ficou no corte, confira', file=sys.stderr)
        segs = [[lo, hi]]
        for x0, x1 in sorted(cut):
            nxt = []
            for p, q in segs:
                if x1 <= p or x0 >= q: nxt.append([p, q]); continue
                if x0 > p: nxt.append([p, x0])
                if x1 < q: nxt.append([x1, q])
            segs = nxt
        keep += [[round(p, 3), round(q, 3)] for p, q in segs if q - p >= .2]
    return keep, log

def teste():
    """o Whisper escreveu só o meio: começo e fim da fala têm que ficar; a muleta e a pausa saem"""
    global words
    r = np.random.default_rng(1); v = lambda s: r.normal(0, .1, int(SR * s)); z = np.zeros(SR // 2)
    x = np.concatenate([v(2), z, v(3), z, v(2)]).astype(np.float32)
    words = lambda *_: ([{'w': 'oi', 'a': 2.6, 'b': 3.5}, {'w': 'né?', 'a': 3.6, 'b': 4.0}, {'w': 'tudo', 'a': 4.1, 'b': 5.4}], x)
    keep, log = limpar('', [(0, 8)])
    assert keep[0][0] == 0 and keep[-1][1] == 8 and log == ['né?'] and not any(p < t < q for p, q in keep for t in (2.25, 3.8)), (keep, log)
    print('ok')

if __name__ == '__main__':
    if sys.argv[1:] == ['--teste']: teste(); sys.exit()
    args = sys.argv[1:]; js = None
    if '--json' in args: i = args.index('--json'); js = args[i + 1]; args = args[:i] + args[i + 2:]
    path, nums = args[0], list(map(float, args[1:]))
    keep, log = limpar(path, list(zip(nums[::2], nums[1::2])))
    print(json.dumps({'manter': keep, 'saiu': log}, ensure_ascii=False))
    if js: json.dump({'manter': keep, 'saiu': log}, open(js, 'w'), ensure_ascii=False)
