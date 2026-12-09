#!/usr/bin/env python3
# Transcreve um vídeo localmente (grátis, offline) e grava em <saida>/:
#   <nome>.transcricao.txt  uma frase por linha: [00:01:02.300 --> 00:01:05.120] texto
#   <nome>.frases.json      [{id, inicio, fim, inicio_s, fim_s, texto}]
#   <nome>.palavras.json    [{inicio_s, fim_s, palavra}]  (para legenda palavra a palavra; só com faster-whisper)
#   <nome>.srt              legenda
#   <nome>.silencios.json   pausas de 0,7 s ou mais
# Motor: whisper.cpp (whisper-cli + modelo ggml) se existir; senão faster-whisper (Mac, Windows, Linux).
# Uso: python transcrever.py <video> [--saida TRABALHO] [--idioma pt] [--motor auto|whispercpp|faster] [--modelo large-v3-turbo]
import sys as _sys, os as _os
if _os.name == "nt" and not _sys.flags.utf8_mode:   # Windows: modo UTF-8 (acentos em caminhos, saídas do ffmpeg e console)
    import subprocess as _sp; _sys.exit(_sp.call([_sys.executable, "-X", "utf8", *_sys.argv]))
import os, re, sys, json, shutil, argparse, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SK = os.path.dirname(HERE)
WIN = os.name == "nt"
VENV_PY = os.path.join(SK, ".venv", "Scripts" if WIN else "bin", "python.exe" if WIN else "python")
GGML = os.environ.get("WHISPER_MODEL", os.path.join(os.path.expanduser("~"), "whisper-models", "ggml-large-v3-turbo.bin"))

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--saida", default="TRABALHO")
ap.add_argument("--idioma", default="pt")
ap.add_argument("--motor", default="auto", choices=["auto", "whispercpp", "faster"])
ap.add_argument("--modelo", default="large-v3-turbo", help="faster-whisper: tiny/base/small/medium/large-v3/large-v3-turbo")
a = ap.parse_args()

motor = a.motor
if motor == "auto":
    motor = "whispercpp" if (shutil.which("whisper-cli") and os.path.isfile(GGML)) else "faster"
if motor == "faster":
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        if os.path.exists(VENV_PY) and os.path.abspath(sys.executable) != os.path.abspath(VENV_PY):
            sys.exit(subprocess.call([VENV_PY, os.path.abspath(__file__), *sys.argv[1:], "--motor", "faster"]))
        raise SystemExit("faster-whisper não instalado: rode scripts/preparar.py --instalar")


def ts(s):
    h, r = divmod(s, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


os.makedirs(a.saida, exist_ok=True)
nome = os.path.splitext(os.path.basename(a.video))[0]
base = os.path.join(a.saida, nome)
tmp = tempfile.mkdtemp()
wav = os.path.join(tmp, "audio.wav")
if not subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", a.video],
                      capture_output=True, text=True).stdout.strip():
    raise SystemExit(f"ERRO: {a.video} não tem áudio — use o arquivo com som (ou o da câmera que gravou o áudio)")
print(">> extraindo áudio...", flush=True)
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", a.video, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav], check=True)

print(">> pausas (>= 0,7 s)...", flush=True)
log = subprocess.run(["ffmpeg", "-i", wav, "-af", "silencedetect=noise=-35dB:d=0.7", "-f", "null", "-"], capture_output=True, text=True).stderr
silencios, ini = [], None
for ln in log.splitlines():
    m = re.search(r"silence_start: ([\d.]+)", ln)
    if m: ini = float(m.group(1)); continue
    m = re.search(r"silence_end: ([\d.]+)", ln)
    if m and ini is not None:
        f = float(m.group(1))
        silencios.append({"inicio": ts(ini), "fim": ts(f), "inicio_s": round(ini, 3), "fim_s": round(f, 3), "duracao_s": round(f - ini, 2)})
        ini = None

print(f">> transcrevendo com {motor} (pode levar alguns minutos)...", flush=True)
segs, palavras = [], []
if motor == "whispercpp":
    out = os.path.join(tmp, "w")
    subprocess.run(["whisper-cli", "-m", GGML, "-l", a.idioma, "-f", wav, "-oj", "-of", out, "-np", "-pp"], check=True)
    for it in json.load(open(out + ".json", encoding="utf-8")).get("transcription", []):
        segs.append((it["offsets"]["from"] / 1000, it["offsets"]["to"] / 1000, it.get("text", "").strip()))
else:
    from faster_whisper import WhisperModel
    model = WhisperModel(a.modelo, device="auto", compute_type="int8")
    import wave, numpy as np   # lê o WAV direto: evita o decodificador PyAV (versões novas quebram o faster-whisper)
    with wave.open(wav) as w:
        audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
    it, info = model.transcribe(audio, language=a.idioma, word_timestamps=True, vad_filter=True)
    for s in it:
        segs.append((s.start, s.end, s.text.strip()))
        palavras += [{"inicio_s": round(w.start, 3), "fim_s": round(w.end, 3), "palavra": w.word.strip()} for w in (s.words or [])]
        print(f"   {ts(s.end)}", end="\r", flush=True)

frases = [{"id": i + 1, "inicio": ts(s), "fim": ts(e), "inicio_s": round(s, 3), "fim_s": round(e, 3), "texto": t}
          for i, (s, e, t) in enumerate(x for x in segs if x[2])]
json.dump(frases, open(base + ".frases.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(silencios, open(base + ".silencios.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
if palavras:
    json.dump(palavras, open(base + ".palavras.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with open(base + ".transcricao.txt", "w", encoding="utf-8") as f:
    for fr in frases: f.write(f"[{fr['inicio']} --> {fr['fim']}] {fr['texto']}\n")
with open(base + ".srt", "w", encoding="utf-8") as f:
    for fr in frases:
        f.write(f"{fr['id']}\n{fr['inicio'].replace('.', ',')} --> {fr['fim'].replace('.', ',')}\n{fr['texto']}\n\n")
shutil.rmtree(tmp, ignore_errors=True)
print(json.dumps({"motor": motor, "frases": len(frases), "palavras": len(palavras), "silencios": len(silencios),
                  "duracao": frases[-1]["fim"] if frases else None, "arquivos": base + ".*"}, ensure_ascii=False))
