#!/usr/bin/env bash
# Instala as skills edicao-completa e capcut-editavel no Claude Code (Mac/Linux)
# e, com a sua autorização, o que elas precisam (ffmpeg, Node, HyperFrames, som, transcrição).
# Uso: ./install.sh   (de dentro da pasta clonada; rode de novo para atualizar)
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
DST="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
mkdir -p "$DST"
for s in edicao-completa capcut-editavel; do
  if [ "$SRC/skills/$s" != "$DST/$s" ]; then
    rsync -a --delete --exclude .venv --exclude 'fonts/.index.json' --exclude __pycache__ "$SRC/skills/$s/" "$DST/$s/"
    echo "skill copiada: $DST/$s"
  fi
done
PY="$(command -v python3 || command -v python || true)"
[ -n "$PY" ] || { echo "Instale o Python 3.9+ primeiro (python.org ou: brew install python)"; exit 1; }
echo
"$PY" "$DST/edicao-completa/scripts/preparar.py" --projeto "$HOME" && exit 0
echo
read -r -p "Instalar o que falta agora? [s/N] " ok
case "$ok" in
  [sSyY]*) "$PY" "$DST/edicao-completa/scripts/preparar.py" --projeto "$HOME" --instalar ;;
  *) echo "Ok. Depois peça ao Claude: \"prepare a edição de vídeo\"." ;;
esac
