#!/bin/bash
# Makes public/assets/audio again, from the original recordings to the finished files. About ten minutes on a quiet machine.
#
#   art/audio/build.sh <work folder>
#
# Needs python3 with numpy, scipy and matplotlib (PYTHON=... takes another one), and ffmpeg (on a Mac with Apple's AAC encoder, elsewhere its own one is used).
# AUDIO_PUBLIC=<folder> puts the result somewhere else, to compare it.
# Afterwards: node art/audio/prove.mjs <proof folder>, then python3 art/audio/build/check.py <proof folder>
set -euo pipefail
[ $# -eq 1 ] || { sed -n 2,9p "$0"; exit 1; }
here=$(cd "$(dirname "$0")" && pwd); py=${PYTHON:-python3}; mkdir -p "$1/src" "$1/out"; export AUDIO_SRC=$(cd "$1/src" && pwd) AUDIO_OUT=$(cd "$1/out" && pwd) PYTHONDONTWRITEBYTECODE=1
"$py" "$here/fetch.py" "$AUDIO_SRC"
"$py" "$here/build/music.py" & music=$!
"$py" "$here/build/sfx_souls.py"
"$py" "$here/build/sfx_retro.py"
"$py" "$here/build/retro_music.py"
wait $music
"$py" "$here/build/pack.py"
"$py" "$here/build/seams.py"
