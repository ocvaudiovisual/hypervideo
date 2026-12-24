# Biblioteca mínima para escrever projetos do CapCut desktop (Mac e Windows; draft_info.json em texto aberto).
# As peças (segmentos/materiais) foram clonadas de projetos reais e ficam em ../templates/pieces.json; cada clone
# ganha ids novos. Unidades do CapCut: tempo em microssegundos; posição transform x/y em [-1,1]
# (x: -1 esquerda .. 1 direita; y: 1 topo .. -1 base), relativas à metade do quadro.
import os, re, sys, json, copy, math, time, uuid, glob, shutil, platform, plistlib, subprocess

SK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = json.load(open(os.path.join(SK, "templates", "pieces.json"), encoding="utf-8"))
WIN = sys.platform.startswith("win")
MAC = sys.platform == "darwin"
US = 1_000_000

# calibração (medida no CapCut 9.9, quadro 1080x1920 — ver templates/calibration.json):
#   fonte em px = SIZE_PX * size · espaço extra entre letras = letter_spacing * LETTER_EM * fonte
#   altura de linha = (LINE_BASE + line_spacing * LINE_EM) * fonte
CAL = json.load(open(os.path.join(SK, "templates", "calibration.json"), encoding="utf-8"))
SIZE_PX, LETTER_EM, LINE_BASE, LINE_EM = CAL["px_per_size"], CAL["letter_em_per_unit"], CAL["line_base_em"], CAL["line_em_per_unit"]


# ------------------------------------------------------------------ onde o CapCut guarda as coisas
def _drafts_candidates():
    if WIN:
        la = os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local"))
        return [os.path.join(la, "CapCut", "User Data", "Projects", "com.lveditor.draft")]
    return [os.path.expanduser("~/Movies/CapCut/User Data/Projects/com.lveditor.draft"),
            # versão da App Store (sandbox)
            os.path.expanduser("~/Library/Containers/com.lemon.lvoverseas/Data/Movies/CapCut/User Data/Projects/com.lveditor.draft")]

def drafts_dir():
    """pasta de projetos do CapCut (CAPCUT_DRAFTS_DIR sobrescreve). Entre várias, a usada mais recentemente."""
    env = os.environ.get("CAPCUT_DRAFTS_DIR")
    if env: return env
    found = [d for d in _drafts_candidates() if os.path.isfile(os.path.join(d, "root_meta_info.json"))]
    if not found: return None
    return max(found, key=lambda d: os.path.getmtime(os.path.join(d, "root_meta_info.json")))

def fonts_dir():
    """pasta de fontes do usuário (o CapCut só usa fonte instalada; a skill instala lá)"""
    if WIN: return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local")), "Microsoft", "Windows", "Fonts")
    if MAC: return os.path.expanduser("~/Library/Fonts")
    return os.path.expanduser("~/.local/share/fonts")

def capcut_version():
    """versão instalada do CapCut ('9.9.4888') ou None"""
    try:
        if MAC:
            for app in ["/Applications/CapCut.app", os.path.expanduser("~/Applications/CapCut.app")]:
                pl = os.path.join(app, "Contents", "Info.plist")
                if os.path.exists(pl): return plistlib.load(open(pl, "rb")).get("CFBundleShortVersionString")
        if WIN:
            la = os.environ.get("LOCALAPPDATA", "")
            vers = [os.path.basename(p) for p in glob.glob(os.path.join(la, "CapCut", "Apps", "*")) if os.path.basename(p)[:1].isdigit()]
            if vers: return max(vers, key=lambda v: [int(x) if x.isdigit() else 0 for x in v.replace("-", ".").split(".")])
    except Exception:
        pass
    return None

def json_path(p):
    """caminho como o CapCut grava no JSON (Windows usa barras normais: C:/Users/...)"""
    return p.replace("\\", "/") if WIN else p

def install_font(src):
    """copia um .ttf para a pasta de fontes do usuário (Windows: registra também no HKCU). True se foi novo."""
    dst_dir = fonts_dir(); os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, os.path.basename(src))
    if os.path.exists(dst) and os.path.getsize(dst) == os.path.getsize(src): return False
    shutil.copy2(src, dst)
    if WIN:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, os.path.splitext(os.path.basename(src))[0] + " (TrueType)", 0, winreg.REG_SZ, dst)
    return True


# ------------------------------------------------------------------ utilidades
# ids estáveis: com key("take:#v1") antes de cada peça, a mesma peça ganha os mesmos ids em toda geração do projeto.
# É o que deixa a atualização (juntar.py) saber qual clipe é qual depois que o usuário mexeu no projeto.
_KEY, _SEEN = None, {}
def key(k):
    """identidade da próxima peça; k repetido ganha número"""
    global _KEY
    n = _SEEN[k] = _SEEN.get(k, 0) + 1; _KEY = f"{k}#{n}"
def uid(label=None):
    if _KEY is None or label is None: return str(uuid.uuid4()).upper()
    n = _SEEN[(_KEY, label)] = _SEEN.get((_KEY, label), 0) + 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"hypervideo/{_KEY}/{label}/{n}")).upper()
def capcut_open():
    """o CapCut está aberto? (ele regrava o projeto por cima ao fechar)"""
    try:
        if WIN: return "CapCut.exe" in subprocess.run(["tasklist", "/FI", "IMAGENAME eq CapCut.exe"], capture_output=True, text=True, errors="ignore").stdout
        return subprocess.run(["pgrep", "-x", "CapCut"], capture_output=True).returncode == 0
    except OSError: return False
def us(t): return int(round(t * US))
def probe_dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", p]))
def rgb01(css):
    """'rgb(1, 2, 3)' / 'rgba(1,2,3,.5)' -> ([r,g,b] 0-1, alpha)"""
    v = [float(x) for x in css[css.index("(") + 1:css.index(")")].replace("/", ",").split(",") if x.strip()]
    return [round(c / 255, 4) for c in v[:3]], (v[3] if len(v) > 3 else 1.0)
def effect_path(resource_id):
    """pasta do efeito no cache do CapCut; '' se ainda não foi baixado (aí o CapCut resolve pelo resource_id)"""
    found = glob.glob(os.path.join(os.path.dirname(os.path.dirname(drafts_dir() or "")), "Cache", "effect", resource_id, "*"))
    return next((json_path(p) for p in found if os.path.isdir(p) and not p.endswith("_tmp")), "")

def volume_curve(raw, volume, dur):
    """faixa "volume" do data-automation do HyperFrames -> [(tempo no clipe em s, ganho linear)], já multiplicada pelo
    data-volume (é o que o HyperFrames toca; teto de +12 dB). [] se não houver. No CapCut o quadro-chave de volume é
    ABSOLUTO: substitui o volume do clipe (medido num projeto exportado)."""
    lane = next((l for l in json.loads(raw)["lanes"] if l["target"] == "volume"), None) if raw else None
    top = 10 ** (12 / 20)
    pts = sorted(((max(0.0, float(p["t"])), min(top, float(p["v"])), max(-1.0, min(1.0, float(p.get("curve") or 0))))
                  for p in (lane or {}).get("points", [])), key=lambda p: p[0])
    out = {}
    for (t, v, bend), (t1, v1, _) in zip(pts, pts[1:] + pts[-1:]):
        # shortcut: segmento curvo vira retas de 0,1 s; a curva desenhada no Studio (viaX/viaY) vira reta — amostrar se alguém usar
        n = max(1, math.ceil((t1 - t) * 10)) if bend else 1
        for k in range(n): out[t + (t1 - t) * k / n] = v + (v1 - v) * (k / n) ** 2 ** (2 * bend)
    out = [(t, max(0.0, min(top, volume * v))) for t, v in sorted(out.items())]
    while len(out) > 1 and out[-2][0] >= dur: out.pop()
    if len(out) > 1 and out[-1][0] > dur:   # ponto depois do fim do clipe: corta no fim, com o valor da reta ali
        (t0, v0), (t1, v1) = out[-2:]; out[-1] = (dur, v0 + (v1 - v0) * (dur - t0) / (t1 - t0))
    return out

def temperature(raw):
    """data-color-grading do HyperFrames -> (temperature do CapCut, sobrou ajuste que não vai?). Compara vermelho e azul num
    cinza claro (0,75), que é o que o controle de temperatura do CapCut muda (ver calibration.json)."""
    g = json.loads(raw) if raw else {}
    if g.get("enabled") is False: return 0.0, False
    adj, cur = g.get("adjust") or {}, g.get("curves") or {}
    def at(pts, x=0.75):
        pts = sorted(pts or [[0, 0], [1, 1]])
        (x0, y0), (x1, y1) = next(((p, q) for p, q in zip(pts, pts[1:]) if p[0] <= x <= q[0]), ([0, 0], [1, 1]))
        return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    d = 0.16 * float(adj.get("temperature") or 0) + at(cur.get("red")) - at(cur.get("blue"))   # 0.16: shader do HyperFrames, ±0.08 em R e B
    rest = [v for k, v in adj.items() if k != "temperature"] + [v for k, v in cur.items() if k not in ("red", "blue")] \
        + [v for k, v in g.items() if k not in ("adjust", "curves", "intensity", "enabled")]
    return max(-1.0, min(1.0, d * float(g.get("intensity", 1)) / CAL["temperature"]["rb_a_075"])), any(rest)

def hex_color(css):
    c, a = rgb01(css)
    return "#" + "".join(f"{round(x * 255):02X}" for x in c), a

def shadow(css, scale=1.0):
    """text-shadow do navegador -> (cor '#RRGGBB', opacidade, distância, desfoque, ângulo) da sombra nativa; None se não há.
    A sombra do CapCut é uma só e bem mais forte que a do navegador com os mesmos números (medido no CapCut 10 sobre fundos lisos,
    desfoques de 8 a 45 px, textos de 70 e 170 px). Várias sombras viram uma: cor média, opacidades somadas."""
    B = CAL["shadow"]; L = []
    for m in re.finditer(r"(rgba?\([^)]*\))\s+(-?[\d.]+)px\s+(-?[\d.]+)px\s+([\d.]+)px", css or ""):
        c, a = rgb01(m.group(1)); x, y, blur = [float(v) * scale for v in m.groups()[1:]]
        if a > 0: L.append((c, a, x, y, blur))
    if not L: return None
    tot = sum(l[1] for l in L); mean = lambda f: sum(f(l) * l[1] for l in L) / tot
    # sem desfoque a sombra é chapada e a opacidade vale igual; a partir de blur_soft_px vale alpha_soft dela
    alpha = sum(a * max(B["alpha_soft"], 1 - (1 - B["alpha_soft"]) * blur / B["blur_soft_px"]) for _, a, _, _, blur in L)
    x, y = mean(lambda l: l[2]), mean(lambda l: l[3])
    dist = math.hypot(x, y)
    return ("#" + "".join(f"{round(mean(lambda l: l[0][i]) * 255):02X}" for i in range(3)), round(min(1.0, alpha), 3),
            round(dist * B["distance_per_px"], 2), round(min(B["blur_max"], max(l[4] for l in L) * B["blur_per_px"]), 3),
            round(math.degrees(math.atan2(-y, x)), 1) if dist else -90.0)

# fontes: (família, peso) -> arquivo .ttf estático instalado. Preenchido por fonts.resolve() no hf_to_capcut.
FONT_MAP = {}
def font_path(family, weight=500):
    opts = FONT_MAP.get(family) or FONT_MAP.get("*") or {}
    if not opts: raise SystemExit(f"fonte não resolvida: {family}")
    w = min(opts, key=lambda k: abs(k - int(weight)))
    return json_path(opts[w])

def _platform_info():
    pinfo = copy.deepcopy(P["draft_base"]["platform"])
    pinfo.update({"os": "windows" if WIN else "mac", "os_version": platform.release() if WIN else platform.mac_ver()[0],
                  "app_version": capcut_version() or pinfo.get("app_version", ""),
                  "device_id": "", "hard_disk_id": "", "mac_address": ""})
    return pinfo


class Draft:
    def __init__(self, name, width=1080, height=1920):
        self.name = name
        self.D = copy.deepcopy(P["draft_base"])
        self.D.update({"name": name, "canvas_config": {"ratio": "original", "width": width, "height": height, "background": None}})
        self.D["platform"] = _platform_info(); self.D["last_modified_platform"] = _platform_info()
        self.W, self.H = width, height
        # o tamanho do texto no CapCut depende do formato do quadro (medido: 1080x1920=1, 1080x1080=0.856, 1440x1080=1.149, 1920x1080=1.515)
        self.text_k = (width / 1080) * (height / 1920) ** CAL.get("canvas_h_exp", 0.27)
        # shortcut: do CapCut 10 em diante o 1920x1080 renderiza 1,47x maior que a tabela acima (9.9); só medido em 16:9, recalibrar outros horizontais ou se o CapCut mudar de novo
        if width > height and int((capcut_version() or "10").split(".")[0]) >= 10: self.text_k *= 1.47

    # ------------------------------------------------------------ materiais e faixas
    def _refs(self, refs):
        out = []
        for kind, m in refs:
            m = copy.deepcopy(m); m["id"] = uid(kind)
            self.D["materials"].setdefault(kind, []).append(m); out.append(m["id"])
        return out

    def track(self, ttype, overlay=False):
        n = sum(t["type"] == ttype for t in self.D["tracks"])
        t = {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"hypervideo/faixa/{ttype}/{n}")).upper(), "type": ttype, "flag": 2 if (overlay and ttype == "video") else 0, "attribute": 0, "name": "",
             "is_default_name": True, "track_color_tag": "", "segments": []}
        self.D["tracks"].append(t); return t

    def media(self, path, kind="video", dur=None, has_audio=False, w=None, h=None, crop=None, library=None):
        """crop: (x0, y0, x1, y1) em fração da mídia (0-1) — recorte do CapCut. library: material de um som da biblioteca do CapCut
        (sons_capcut.py); entra na timeline como efeito dela, e não como arquivo solto"""
        if library:
            m = copy.deepcopy(library); m["id"] = uid("som")
            if not os.path.isfile(m.get("path", "")): m["path"] = json_path(path)
            self.D["materials"].setdefault("audios", []).append(m); return m["id"]
        if kind == "audio":
            m = copy.deepcopy(P["audio_mat"])
            m.update({"id": uid("som"), "path": json_path(path), "type": "music", "name": os.path.splitext(os.path.basename(path))[0],
                      "duration": us(dur if dur is not None else probe_dur(path)), "category_name": "local", "music_id": "", "app_id": 0, "source_platform": 0})
            self.D["materials"].setdefault("audios", []).append(m)
        else:
            m = copy.deepcopy(P["video_mat"])
            photo = kind == "photo"
            m.update({"id": uid("midia"), "path": json_path(path), "type": "photo" if photo else "video",
                      "duration": 10800000000 if photo else us(dur if dur is not None else probe_dur(path)),
                      "has_audio": has_audio, "width": w or self.W, "height": h or self.H,
                      "material_name": os.path.basename(path), "unique_id": "", "local_material_id": uid("local").lower()})
            if crop:
                x0, y0, x1, y1 = [round(v, 5) for v in crop]
                m["crop"] = {"upper_left_x": x0, "upper_left_y": y0, "upper_right_x": x1, "upper_right_y": y0,
                             "lower_left_x": x0, "lower_left_y": y1, "lower_right_x": x1, "lower_right_y": y1}
            self.D["materials"].setdefault("videos", []).append(m)
        return m["id"]

    def _ri(self, track):
        return self.D["tracks"].index(track)

    def _fade(self, refs, fade):
        """fade de áudio (entrada, saída em s) num material audio_fades novo, ligado ao segmento"""
        f = copy.deepcopy(next(m for k, m in P["audio_refs"] if k == "audio_fades")); f["id"] = uid("fade")
        f.update({"fade_in_duration": us(fade[0]), "fade_out_duration": us(fade[1])})
        self.D["materials"].setdefault("audio_fades", []).append(f); refs.append(f["id"])

    @staticmethod
    def _kfs(kfs):
        """{'KFTypeVolume'|'KFTypeScaleX'|...: [(tempo NA MÍDIA em s, valor)]} -> common_keyframes do segmento"""
        return [{"id": uid(prop), "material_id": "", "property_type": prop, "keyframe_list": [
            {"id": uid(prop + "/ponto"), "curveType": "Line", "time_offset": us(t), "left_control": {"x": 0.0, "y": 0.0},
             "right_control": {"x": 0.0, "y": 0.0}, "values": [round(v, 5)], "string_value": "", "graphID": ""} for t, v in pts]}
            for prop, pts in (kfs or {}).items()]

    def video(self, track, mat, src, start, length, render_index=0, volume=1.0, clip=None, kfs=None, fade=None, temperature=0.0):
        """clip: {'scale','x','y','rot','alpha'} (x/y em unidades do CapCut, -1..1).
        kfs: {'KFTypeScaleX'|'KFTypePositionX'|'KFTypePositionY'|'KFTypeRotation'|'KFTypeAlpha'|'KFTypeVolume': [(tempo NA MÍDIA em s, valor)]}
        temperature: ajuste nativo de cor, -1 (frio) .. 1 (quente)"""
        c = {"scale": 1.0, "x": 0.0, "y": 0.0, "rot": 0.0, "alpha": 1.0, **(clip or {})}
        s = copy.deepcopy(P["video_seg"])
        refs = self._refs(P["video_refs"])
        if fade and (fade[0] or fade[1]): self._fade(refs, fade)
        if temperature:
            e = copy.deepcopy(P["temperature"]); path = effect_path(e["resource_id"])
            e.update({"id": uid("temperatura"), "value": round(max(-1.0, min(1.0, temperature)), 4), "path": path, "lumi_hub_path": path and path + "/lumi_hub_path"})
            self.D["materials"].setdefault("effects", []).append(e); refs.append(e["id"])
        s.update({"id": uid("clipe"), "material_id": mat, "extra_material_refs": refs,
                  "source_timerange": {"start": us(src), "duration": us(length)},
                  "target_timerange": {"start": us(start), "duration": us(length)},
                  "render_index": render_index, "track_render_index": self._ri(track),
                  "volume": volume, "last_nonzero_volume": max(volume, 1.0), "common_keyframes": self._kfs(kfs), "keyframe_refs": []})
        s["clip"] = {"scale": {"x": round(c["scale"], 5), "y": round(c["scale"], 5)}, "rotation": round(c["rot"], 3), "rotation3d": [],
                     "transform": {"x": round(c["x"], 5), "y": round(c["y"], 5)},
                     "flip": {"vertical": False, "horizontal": False}, "alpha": round(c["alpha"], 4)}
        track["segments"].append(s); return s

    def audio(self, track, mat, start, length, volume=1.0, src=0.0, fade=None, kfs=None):
        s = copy.deepcopy(P["audio_seg"])
        refs = self._refs([(k, m) for k, m in P["audio_refs"] if k != "audio_fades"])
        if fade and (fade[0] or fade[1]): self._fade(refs, fade)
        s.update({"id": uid("clipe"), "material_id": mat, "extra_material_refs": refs,
                  "source_timerange": {"start": us(src), "duration": us(length)},
                  "target_timerange": {"start": us(start), "duration": us(length)},
                  "track_render_index": self._ri(track), "volume": volume, "last_nonzero_volume": volume or 1.0,
                  "common_keyframes": self._kfs(kfs), "keyframe_refs": []})
        track["segments"].append(s); return s

    def text(self, track, start, length, runs, cx, cy, align="center", anim_in=None, anim_in_dur=0.4,
             shadow=None, render_index=15000, letter_px=0.0, line_px=None, rotation=0.0, bg=None):
        """runs: [{'s': texto, 'px': tamanho em px no quadro, 'family': 'Montserrat', 'weight': 400-900, 'color': 'rgb(..)'}]
        ('\\n' quebra linha). cx, cy: centro do texto em px do quadro. letter_px: espaço extra entre letras (CSS letter-spacing
        em px). line_px: altura de linha (CSS line-height em px), usada quando o texto tem mais de uma linha.
        bg: caixa atrás do texto {'color': 'rgb(..)', 'pad_x': px, 'pad_y': px, 'radius': px, 'box_w': px, 'box_h': px} — vira o fundo nativo do
        texto no CapCut (cresce junto com o texto). shadow: resultado de shadow()."""
        text, styles, pos = "", [], 0
        for r in runs:
            s = r["s"]; n = len(s.encode("utf-16-le")) // 2
            if r.get("px"):
                col, a = rgb01(r["color"]) if r.get("color") else ([1, 1, 1], 1)
                styles.append({"fill": {"alpha": a, "content": {"solid": {"color": col}, "render_type": "solid"}},
                               "range": [pos, pos + n], "size": round(r["px"] / (SIZE_PX * self.text_k), 3),
                               "font": {"path": font_path(r.get("family", "*"), r.get("weight", 500)), "id": ""}})
            text += s; pos += n
        # trechos sem estilo (quebras de linha) herdam o vizinho
        for st_i, st in enumerate(styles[:-1]):
            if st["range"][1] < styles[st_i + 1]["range"][0]: st["range"][1] = styles[st_i + 1]["range"][0]
        if styles and styles[-1]["range"][1] < pos: styles[-1]["range"][1] = pos
        main = styles[0] if styles else {"size": 10, "font": {"path": font_path("*", 500)}}
        fpx = max((r.get("px") or 0) for r in runs) or main["size"] * SIZE_PX * self.text_k
        letter = round(letter_px / (LETTER_EM * fpx), 4) if letter_px else 0.0
        line = round((line_px / fpx - LINE_BASE) / LINE_EM, 4) if (line_px and "\n" in text) else 0.0
        m = copy.deepcopy(P["text_mat"])
        m.update({"id": uid("texto"), "content": json.dumps({"styles": styles, "text": text}, ensure_ascii=False),
                  "font_size": main["size"], "text_size": 30, "font_path": main["font"]["path"], "fonts": [],
                  "alignment": {"left": 0, "start": 0, "center": 1, "right": 2, "end": 2}.get(align, 1),
                  "line_spacing": line, "letter_spacing": letter, "fixed_width": -1.0, "fixed_height": -1.0,
                  "background_style": 0, "background_alpha": 0.0, "border_width": 0.0, "bold_width": 0.0})
        if bg:
            m.update(self._bg(bg, fpx))
        if shadow:
            col, al, dist, blur, ang = shadow; rad = math.radians(ang)
            for st in styles:   # o CapCut desenha a sombra do trecho; os campos do material são os que aparecem no painel
                st["shadows"] = [{"content": {"solid": {"color": [round(int(col[i:i + 2], 16) / 255, 4) for i in (1, 3, 5)]}, "render_type": "solid"},
                                  "alpha": al, "distance": dist, "diffuse": round(blur / 18, 5), "angle": ang, "thickness_projection_enable": False,
                                  "thickness_projection_distance": 0, "thickness_projection_angle": -90}]
            m.update({"content": json.dumps({"styles": styles, "text": text}, ensure_ascii=False), "has_shadow": True, "shadow_color": col,
                      "shadow_alpha": al, "shadow_distance": dist, "shadow_smoothing": blur, "shadow_angle": ang,
                      "shadow_point": {"x": round(dist / 5.5 * math.cos(rad), 4), "y": round(dist / 5.5 * math.sin(rad), 4)}})
        else:
            m.update({"has_shadow": False})
        self.D["materials"].setdefault("texts", []).append(m)
        anims = []
        if anim_in and anim_in in P["text_anims"]:
            a = copy.deepcopy(P["text_anims"][anim_in]); a["start"] = 0; a["duration"] = us(min(anim_in_dur, length * .5)); anims.append(a)
        am = copy.deepcopy(P["text_refs"][0][1]); am["id"] = uid("animacao"); am["animations"] = anims
        self.D["materials"].setdefault("material_animations", []).append(am)
        s = copy.deepcopy(P["text_seg"])
        s.update({"id": uid("clipe"), "material_id": m["id"], "extra_material_refs": [am["id"]],
                  "source_timerange": {"start": 0, "duration": us(length)},
                  "target_timerange": {"start": us(start), "duration": us(length)},
                  "render_index": render_index, "track_render_index": self._ri(track), "common_keyframes": [], "keyframe_refs": []})
        s["clip"] = {"scale": {"x": 1.0, "y": 1.0}, "rotation": round(rotation, 2), "rotation3d": [],   # graus, horário (= CSS)
                     "transform": {"x": round((cx - self.W / 2) / (self.W / 2), 5), "y": round((self.H / 2 - cy) / (self.H / 2), 5)},
                     "flip": {"vertical": False, "horizontal": False}, "alpha": 1.0}
        track["segments"].append(s); return s

    @staticmethod
    def _bg(bg, fpx):
        """caixa do navegador (folga em px + raio em px) -> campos de fundo do texto no CapCut (ver calibration.json 'bg')"""
        B = CAL["bg"]
        col, a = hex_color(bg["color"])
        return {"background_style": B["style"], "background_color": col, "background_alpha": round(a, 3),
                "background_width": round(max(0.0, (bg["pad_x"] / fpx - B["pad_x_base_em"]) / B["pad_x_em_per_unit"]), 4),
                "background_height": round(max(0.0, (bg["pad_y"] / fpx - B["pad_y_base_em"]) / B["pad_y_em_per_unit"]), 4),
                "background_round_radius": round(min(1.0, max(0.0, bg["radius"] / (min(bg["box_w"], bg["box_h"]) / 2))), 4) if bg.get("radius") else 0.0,
                "background_horizontal_offset": 0.0, "background_vertical_offset": 0.0}

    # ------------------------------------------------------------ gravação
    def _folder(self):
        DRAFTS = drafts_dir()
        if not DRAFTS: raise SystemExit("pasta de projetos do CapCut não encontrada — abra o CapCut uma vez ou defina CAPCUT_DRAFTS_DIR")
        return DRAFTS, os.path.join(DRAFTS, re.sub(r'[<>:"/\\|?*]', "-", self.name).rstrip(". "))   # nome de pasta válido também no Windows

    def update(self, base_path, backup_dir):
        """leva para o projeto que já existe só o que mudou desde a última geração (base_path); o que o usuário editou fica.
        Devolve (pasta, relatório)."""
        import juntar
        DRAFTS, dst = self._folder()
        if not os.path.isdir(dst): raise SystemExit(f"não achei o projeto {dst} — rode sem --atualizar para criar")
        if not os.path.exists(base_path): raise SystemExit("este projeto foi criado por uma versão antiga do conversor, sem os dados para juntar as edições. "
                                                            "Crie com outro nome uma vez; a partir daí --atualizar funciona")
        if capcut_open(): raise SystemExit("feche o CapCut antes: ele grava por cima do projeto ao fechar")
        tl = json.load(open(os.path.join(dst, "Timelines", "project.json"), encoding="utf-8"))["main_timeline_id"]
        alvos = [os.path.join(dst, *p) for p in (("draft_info.json",), ("draft_content.json",), ("Timelines", tl, "draft_info.json"), ("Timelines", tl, "draft_content.json"))]
        atual = max((p for p in alvos[:2] if os.path.exists(p)), key=os.path.getmtime)   # no Windows o CapCut pode usar o draft_content
        user = json.load(open(atual, encoding="utf-8")); base = json.load(open(base_path, encoding="utf-8"))
        new, rel = juntar.juntar(user, base, self.D)
        copia = os.path.join(backup_dir, f"{os.path.basename(dst)} {time.strftime('%Y-%m-%d %H%M%S')}")
        shutil.copytree(dst, copia); rel["copia_de_seguranca"] = copia
        body = json.dumps(new, ensure_ascii=False)
        for p in alvos:
            with open(p + ".novo", "w", encoding="utf-8") as f: f.write(body)
            os.replace(p + ".novo", p)
        for p, achar in ((os.path.join(dst, "draft_meta_info.json"), lambda j: [j]),
                         (os.path.join(DRAFTS, "root_meta_info.json"), lambda j: [e for e in j.get("all_draft_store", []) if e.get("draft_fold_path") == json_path(dst)])):
            j = json.load(open(p, encoding="utf-8"))
            for e in achar(j): e["tm_duration"] = new["duration"]
            with open(p + ".novo", "w", encoding="utf-8") as f: json.dump(j, f, ensure_ascii=False)
            os.replace(p + ".novo", p)
        return dst, rel

    def save(self, cover_from=None):
        D = self.D
        DRAFTS, dst = self._folder()
        D["duration"] = max((sg["target_timerange"]["start"] + sg["target_timerange"]["duration"]) for t in D["tracks"] for sg in t["segments"])
        for t in D["tracks"]:
            seg = sorted(t["segments"], key=lambda s: s["target_timerange"]["start"])
            for a, b in zip(seg, seg[1:]):
                assert a["target_timerange"]["start"] + a["target_timerange"]["duration"] <= b["target_timerange"]["start"] + 2, f"sobreposição na faixa {t['type']}"
        if os.path.exists(dst):
            raise SystemExit(f"já existe: {dst} — para mudar este projeto use --atualizar; para um vídeo novo use outro nome")
        shutil.copytree(os.path.join(SK, "templates", "skeleton"), dst)
        proj = json.load(open(os.path.join(dst, "Timelines", "project.json"), encoding="utf-8"))
        old_tl, old_pj = proj["main_timeline_id"], proj["id"]
        tl_id, pj_id = uid(), uid()
        os.rename(os.path.join(dst, "Timelines", old_tl), os.path.join(dst, "Timelines", tl_id))
        for root_dir, _, files in os.walk(dst):
            for fn in files:
                if not fn.endswith((".json", ".tmp", ".bak", ".extra")): continue
                f = os.path.join(root_dir, fn)
                try: s = open(f, encoding="utf-8").read()
                except UnicodeDecodeError: continue
                if old_tl in s or old_pj in s:
                    open(f, "w", encoding="utf-8").write(s.replace(old_tl, tl_id).replace(old_pj, pj_id))
        D["id"] = tl_id   # o CapCut só abre se o id do draft_info for o da timeline principal
        body = json.dumps(D, ensure_ascii=False)
        # draft_content.json: nome usado por versões do CapCut no Windows; o mesmo conteúdo não atrapalha as outras
        for p in ["draft_info.json", "draft_content.json", f"Timelines/{tl_id}/draft_info.json", f"Timelines/{tl_id}/draft_content.json"]:
            open(os.path.join(dst, p), "w", encoding="utf-8").write(body)
        if cover_from:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "1", "-i", cover_from, "-frames:v", "1", "-vf", "scale=540:-2",
                            os.path.join(dst, "draft_cover.jpg")], check=True)
        meta = json.load(open(os.path.join(dst, "draft_meta_info.json"), encoding="utf-8"))
        draft_id = uid()
        meta.update({"draft_fold_path": json_path(dst), "draft_id": draft_id, "draft_name": self.name, "tm_duration": D["duration"],
                     "draft_root_path": json_path(DRAFTS), "draft_cover": "draft_cover.jpg"})
        for g in meta.get("draft_materials", []):
            if isinstance(g, dict) and "value" in g: g["value"] = []
        json.dump(meta, open(os.path.join(dst, "draft_meta_info.json"), "w", encoding="utf-8"), ensure_ascii=False)
        root_p = os.path.join(DRAFTS, "root_meta_info.json")
        shutil.copy2(root_p, root_p + ".bak-capcut-editavel")
        root = json.load(open(root_p, encoding="utf-8"))
        entry = copy.deepcopy(root["all_draft_store"][0]) if root.get("all_draft_store") else copy.deepcopy(P["root_entry"])
        entry.update({"draft_cover": json_path(os.path.join(dst, "draft_cover.jpg")), "draft_fold_path": json_path(dst), "draft_id": draft_id,
                      "draft_json_file": json_path(os.path.join(dst, "draft_info.json")), "draft_name": self.name, "tm_duration": D["duration"],
                      "draft_root_path": json_path(DRAFTS), "draft_timeline_materials_size": 0, "tm_draft_removed": 0})
        root.setdefault("all_draft_store", []).insert(0, entry)
        json.dump(root, open(root_p, "w", encoding="utf-8"), ensure_ascii=False)
        return dst


if __name__ == "__main__":   # python capcut_lib.py: confere as contas da curva de volume e da temperatura
    lane = lambda *pts: json.dumps({"version": 1, "lanes": [{"target": "volume", "points": [dict(zip(("t", "v", "curve"), p)) for p in pts]}]})
    near = lambda a, b: len(a) == len(b) and all(abs(x - y) < 1e-3 for p, q in zip(a, b) for x, y in zip(p, q))
    assert volume_curve(None, 1, 5) == [] and volume_curve('{"version":1,"lanes":[{"target":"rate","points":[{"t":0,"v":1}]}]}', 1, 5) == []
    assert near(volume_curve(lane((0, 1), (2, .5)), .4, 5), [(0, .4), (2, .2)])            # multiplica pelo data-volume
    assert near(volume_curve(lane((0, 1), (1, 10)), 1, 5), [(0, 1), (1, 3.981)])           # teto de +12 dB
    assert near(volume_curve(lane((0, 0), (4, 1), (9, 1)), 1, 2), [(0, 0), (2, .5)])       # nada depois do fim do clipe
    c = volume_curve(lane((0, 0, 1), (1, 1)), 1, 5); assert len(c) == 11 and abs(c[5][1] - .0625) < 1e-3   # curva: 0,5^4
    near = lambda raw, v, rest: abs(temperature(raw)[0] - v) < 0.01 and temperature(raw)[1] == rest
    assert near(None, 0, False) and near('{"adjust":{"temperature":-1}}', -.364, False) and near('{"preset":"warm-daylight"}', 0, True)
    assert near('{"curves":{"red":[[0,0],[1,0.905]],"blue":[[0,0],[0.4,0.48],[0.75,0.9],[1,1]]}}', -.5, False)
    assert shadow("none") is None and shadow("rgba(0, 0, 0, 0) 0px 2px 4px") is None
    c, al, dist, blur, ang = shadow("rgba(217, 80, 78, 0.75) 0px 0px 34px"); assert c == "#D9504E" and abs(al - .22) < .03 and dist == 0 and abs(blur - .9) < .05
    c, al, dist, blur, ang = shadow("rgb(0, 0, 0) 4px 4px 0px"); assert (c, al, blur, ang) == ("#000000", 1.0, 0, -45.0) and dist > 0   # sombra dura
    print("ok")
