# Junta três versões de um projeto do CapCut: o que o conversor gerou da última vez (base), o que ele gera agora (novo) e o que
# está no CapCut, com as edições do usuário (atual). Parte do ATUAL e aplica só as diferenças base→novo; onde o usuário mexeu na
# mesma coisa, fica a versão dele e o relatório avisa. Os ids são os mesmos nas três (capcut_lib.key).
import copy, json

QUADRO = 34000   # µs: o CapCut arredonda os tempos para o quadro ao salvar

def igual(a, b):
    """mesmo valor, descontando o arredondamento do CapCut"""
    if isinstance(a, dict) and isinstance(b, dict): return all(igual(a[k], b[k]) for k in a.keys() & b.keys() if k not in ("id", "graphID"))
    if isinstance(a, list) and isinstance(b, list): return len(a) == len(b) and all(map(igual, a, b))
    if isinstance(a, bool) or isinstance(b, bool): return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return abs(a - b) <= (QUADRO if max(abs(a), abs(b)) > 1000 else 1.5e-3)
    if isinstance(a, str) and isinstance(b, str) and a[:1] == b[:1] == "{":   # conteúdo do texto: JSON dentro de string
        try: return igual(json.loads(a), json.loads(b))
        except ValueError: pass
    return a == b

def aplica(atual, base, novo, conflitos, campo=""):
    """escreve em `atual` os campos que mudaram de base para novo; True se mudou algo"""
    mudou = False
    for k in novo:
        if k == "id" or k == "track_render_index" or novo[k] == base.get(k): continue
        nome = f"{campo}{k}"
        if k == "extra_material_refs":   # o CapCut tira e põe itens nesta lista: aplica só o que entrou e o que saiu
            sai, entra = set(base.get(k, [])) - set(novo[k]), [r for r in novo[k] if r not in base.get(k, [])]
            atual[k] = [r for r in atual.get(k, []) if r not in sai] + [r for r in entra if r not in atual.get(k, [])]; mudou = True
        elif isinstance(novo[k], dict) and isinstance(base.get(k), dict) and isinstance(atual.get(k), dict):
            mudou |= aplica(atual[k], base[k], novo[k], conflitos, nome + ".")
        elif k in atual and k in base and not igual(atual[k], base[k]):
            if not igual(atual[k], novo[k]): conflitos.append(nome)
        else: atual[k] = copy.deepcopy(novo[k]); mudou = True
    return mudou

def juntar(atual, base, novo):
    out = copy.deepcopy(atual)
    segs = lambda D: {s["id"]: (s, t) for t in D["tracks"] for s in t["segments"]}
    mats = lambda D: {(k, m["id"]): m for k, L in D["materials"].items() if isinstance(L, list) for m in L if isinstance(m, dict) and "id" in m}
    A, B, N, MA, MB, MN = segs(out), segs(base), segs(novo), mats(out), mats(base), mats(novo)
    comeco = lambda s: s["target_timerange"]["start"]; fim = lambda s: comeco(s) + s["target_timerange"]["duration"]
    nome_mat = {i: m for (k, i), m in {**MB, **MA, **MN}.items()}
    def nome(s):
        m = nome_mat.get(s["material_id"], {})
        try: t = json.loads(m["content"])["text"]
        except (KeyError, ValueError, TypeError): t = m.get("material_name") or m.get("name") or "clipe"
        return f'{comeco(s) / 1e6:.1f}s "{t[:40]}"'
    rel = {"mudaram": [], "entraram": [], "sairam": [], "mantidos_como_voce_deixou": [], "apagados_por_voce_continuam_fora": []}

    # quais materiais são de cada clipe (para dizer o nome do clipe no relatório)
    dono = {i: s for s, _ in list(B.values()) + list(N.values()) for i in [s["material_id"], *s["extra_material_refs"]]}
    mudou, conf = {}, {}
    for (k, i), m in MN.items():
        if (k, i) not in MA:
            if (k, i) not in MB or m != MB[k, i]: out["materials"].setdefault(k, []).append(copy.deepcopy(m)); MA[k, i] = m
        elif (k, i) in MB:
            c = []; s = dono.get(i)
            if aplica(MA[k, i], MB[k, i], m, c) and s: mudou[s["id"]] = s
            if c and s: conf.setdefault(s["id"], []).extend(c)
    mover = []
    for i, (s, t) in N.items():
        if i in A and i in B:
            c = []
            if aplica(A[i][0], B[i][0], s, c): mudou[i] = s
            if c: conf.setdefault(i, []).extend(c)
        elif i in B: 
            if s != B[i][0]: rel["apagados_por_voce_continuam_fora"].append(nome(s))
        elif i not in A:
            mover.append((copy.deepcopy(s), t["id"], t)); rel["entraram"].append(nome(s))
            for r in [s["material_id"], *s["extra_material_refs"]]:   # material que o CapCut tinha descartado por falta de uso
                for (k, j), m in MN.items():
                    if j == r and (k, j) not in MA: out["materials"].setdefault(k, []).append(copy.deepcopy(m)); MA[k, j] = m
    for i in B.keys() - N.keys():
        if i not in A: continue
        s, t = A[i]; b = B[i][0]; mb, ma = MB.get(next((q for q in MB if q[1] == b["material_id"]), None)), MA.get(next((q for q in MA if q[1] == b["material_id"]), None))
        mexido = not all(igual(s.get(c), b.get(c)) for c in ("target_timerange", "source_timerange", "clip", "volume", "common_keyframes", "material_id")) or not igual(mb or {}, ma or {})
        if mexido: rel["mantidos_como_voce_deixou"].append(nome(s) + ": saiu da versão nova, mas você tinha editado")
        else: t["segments"].remove(s); rel["sairam"].append(nome(b))
    for i, c in conf.items(): rel["mantidos_como_voce_deixou"].append(nome((A.get(i) or N[i])[0]) + ": " + ", ".join(sorted(set(c))))
    rel["mudaram"] = [nome(A[i][0]) for i in mudou if i in A]

    # clipe que mudou de tempo e bateu no vizinho vai para outra faixa
    for t in out["tracks"]:
        t["segments"].sort(key=comeco)
        for x, y in zip(t["segments"][:], t["segments"][1:]):
            if fim(x) > comeco(y) + 2 and (x["id"] in mudou or y["id"] in mudou):
                m = y if y["id"] in mudou else x
                if m in t["segments"]: t["segments"].remove(m); mover.append((m, None, t))
    ordem = [t["id"] for t in novo["tracks"]]; posto = {t["id"]: i for i, t in enumerate(ordem and novo["tracks"])}
    for s, pref, modelo in sorted(mover, key=lambda m: comeco(m[0])):
        cabe = lambda t: t["type"] == modelo["type"] and all(fim(x) <= comeco(s) + 2 or comeco(x) >= fim(s) - 2 for x in t["segments"])
        t = next((t for t in out["tracks"] if t["id"] == pref and cabe(t)), None)
        if t is None:
            t = {**{k: v for k, v in modelo.items() if k not in ("segments", "id")}, "id": _livre(pref, out), "segments": []}
            if t["type"] == "video": t["flag"] = 2
            # entra logo acima da faixa que vem antes dela na versão nova (ou da faixa de onde o clipe saiu)
            antes = [k for k, x in enumerate(out["tracks"]) if x["id"] == modelo["id"] or posto.get(x["id"], 1e9) < posto.get(modelo["id"], 1e9)]
            out["tracks"].insert(max(antes, default=len(out["tracks"]) - 1) + 1, t)
        t["segments"].append(s); t["segments"].sort(key=comeco)
    out["tracks"] = [t for i, t in enumerate(out["tracks"]) if t["segments"] or i == 0]
    for i, t in enumerate(out["tracks"]):
        for s in t["segments"]: s["track_render_index"] = i
    out["duration"] = max(fim(s) for t in out["tracks"] for s in t["segments"])
    return out, rel

def _livre(pref, D):
    import uuid
    return pref if pref and all(t["id"] != pref for t in D["tracks"]) else str(uuid.uuid4()).upper()


if __name__ == "__main__":   # python juntar.py: usuário e versão nova mexem no mesmo projeto
    def seg(i, a, d, mat, **k): return {"id": i, "material_id": mat, "extra_material_refs": [], "volume": 1.0, "clip": {"transform": {"x": 0.0, "y": 0.0}},
                                        "target_timerange": {"start": int(a * 1e6), "duration": int(d * 1e6)}, "source_timerange": {"start": 0, "duration": int(d * 1e6)}, "common_keyframes": [], **k}
    txt = lambda i, s, cor=1: {"id": i, "content": json.dumps({"text": s, "styles": [{"color": cor}]})}
    base = {"duration": 0, "materials": {"texts": [txt("m1", "um"), txt("m2", "dois"), txt("m3", "tres"), txt("m4", "quatro")]},
            "tracks": [{"id": "T", "type": "text", "segments": [seg("1", 0, 1, "m1"), seg("2", 1, 1, "m2"), seg("3", 2, 1, "m3"), seg("4", 3, 1, "m4")]}]}
    user = copy.deepcopy(base); us = user["tracks"][0]["segments"]
    user["materials"]["texts"][0]["content"] = txt("m1", "UM do usuário")["content"]          # editou o texto 1
    us[1]["clip"]["transform"]["y"] = .5; us[2]["target_timerange"]["start"] += 16000          # moveu o 2; o 3 só foi arredondado
    del us[3]                                                                                 # apagou o 4
    new = copy.deepcopy(base); ns = new["tracks"][0]["segments"]
    new["materials"]["texts"][0]["content"] = txt("m1", "um novo")["content"]                 # conflito no texto 1
    new["materials"]["texts"][1]["content"] = txt("m2", "dois novo")["content"]               # texto 2 muda, posição não
    ns[2]["target_timerange"] = {"start": 1500000, "duration": 1000000}                       # 3 passa a bater no 2
    ns[3]["volume"] = .5; ns.append(seg("5", 4, 1, "m5")); new["materials"]["texts"].append(txt("m5", "cinco"))
    out, rel = juntar(user, base, new)
    M = {m["id"]: json.loads(m["content"])["text"] for m in out["materials"]["texts"]}; S = {s["id"]: (s, k) for k, t in enumerate(out["tracks"]) for s in t["segments"]}
    assert M["m1"] == "UM do usuário" and any("content" in x for x in rel["mantidos_como_voce_deixou"]), rel
    assert M["m2"] == "dois novo" and S["2"][0]["clip"]["transform"]["y"] == .5
    assert S["3"][0]["target_timerange"]["start"] == 1500000 and S["3"][1] == 1 and S["2"][1] == 0
    assert "4" not in S and len(rel["apagados_por_voce_continuam_fora"]) == 1 and "5" in S and M["m5"] == "cinco"
    same, r2 = juntar(user, base, base); assert same["tracks"] == [{**t, "segments": [{**s, "track_render_index": 0} for s in t["segments"]]} for t in user["tracks"]] and not any(r2.values())
    sem = copy.deepcopy(base); del sem["tracks"][0]["segments"][0:2]
    out, rel = juntar(user, base, sem); ids = {s["id"] for t in out["tracks"] for s in t["segments"]}
    assert ids == {"1", "2", "3"} and len(rel["mantidos_como_voce_deixou"]) == 2   # tirar da versão nova não apaga o que o usuário editou
    print("ok")
