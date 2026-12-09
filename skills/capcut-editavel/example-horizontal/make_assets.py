#!/usr/bin/env python3
# Gera as mídias do exemplo horizontal (3 vídeos de teste e uma música), para o repositório não carregar binários.
import os, subprocess
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
os.makedirs(A, exist_ok=True)
def ff(*args): subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)
V = ["-c:v", "libx264", "-g", "30", "-pix_fmt", "yuv420p"]
ff("-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=30:duration=7", "-f", "lavfi", "-i", "sine=frequency=330:duration=7",
   "-shortest", *V, "-c:a", "aac", os.path.join(A, "take1.mp4"))
ff("-f", "lavfi", "-i", "mandelbrot=size=1920x1080:rate=30", "-t", "5", *V, os.path.join(A, "take2.mp4"))
ff("-f", "lavfi", "-i", "smptehdbars=size=1280x720:rate=30", "-t", "6", *V, os.path.join(A, "broll.mp4"))
ff("-f", "lavfi", "-i", "sine=frequency=440:duration=9", "-af", "volume=0.5", os.path.join(A, "music.wav"))
print("ok:", A)
