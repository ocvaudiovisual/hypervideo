#!/usr/bin/env python3
# Confere batida.py e movimento.py com material de resposta conhecida. Uso: python teste_ritmo.py
import os, sys, math, wave, array, random, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import batida, movimento

def musica(p, bpm, ini, dur=40, sr=11025):
    """bumbo em todo tempo (mais forte no 1º do compasso), chimbal no contratempo e um pouco de ruído"""
    x = [random.gauss(0, 60) for _ in range(int(dur * sr))]; per = 60 / bpm; k = 0
    while ini + k * per < dur - .5:
        for t0, f, amp, queda in ((ini + k * per, 60, 14000 if k % 4 == 0 else 8000, 25), (ini + (k + .5) * per, 4000, 2500, 90)):
            i0 = int(t0 * sr)
            for i in range(int(.12 * sr)): x[i0 + i] += amp * math.exp(-queda * i / sr) * math.sin(2 * math.pi * f * i / sr)
        k += 1
    with wave.open(p, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(array.array("h", [max(-32000, min(32000, int(v))) for v in x]).tobytes())

random.seed(1)
with tempfile.TemporaryDirectory() as d:
    for bpm, ini in ((128, .31), (97.3, .52), (140, .1)):
        p = os.path.join(d, "m.wav"); musica(p, bpm, ini); tudo, grave = batida.ataques(p); per, t0, _ = batida.batida(tudo, grave)
        dif = (t0 - ini) / (60 / bpm); fase = abs(dif - round(dif)) * 60 / bpm; pri = (t0 + batida.compasso(grave, per, t0) * per - ini) / (per * 4)
        assert abs(60 / per - bpm) < .1 and fase < .025 and abs(pri - round(pri)) < .05, (bpm, 60 / per, fase, pri)
parado, anda = [.2] * 30, [5, 9, 14, 9, 6, 3]
assert movimento.momentos(parado + anda + parado + [40] + parado) == [(30, 36, 14, False), (66, 67, 40, True)]
print("ok")
