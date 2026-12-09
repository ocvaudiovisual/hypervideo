#!/usr/bin/env python3
# Gera as mídias do exemplo (vídeo de teste 1080x1920 com som e um "pop"), para o repositório não carregar binários.
import os, subprocess
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
os.makedirs(A, exist_ok=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1080x1920:rate=30:duration=6",
                "-f", "lavfi", "-i", "sine=frequency=220:duration=6", "-shortest", "-c:v", "libx264", "-g", "30", "-pix_fmt", "yuv420p",
                "-c:a", "aac", os.path.join(A, "footage.mp4")], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=880:duration=0.2",
                "-af", "afade=t=out:st=0.02:d=0.18", os.path.join(A, "pop.wav")], check=True)
print("ok:", A)
