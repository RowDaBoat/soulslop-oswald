#!/bin/zsh
# art/knight/make.sh [OUT.glb] [build.py --bake options] : the whole knight from nothing: sections -> bake -> pack, 3 to 4 minutes from an empty work folder. Same source = same mesh and same retro pictures, whatever was baked before (plate maps differ by render noise only). Then put it into the game with deliver.sh OUT.glb
# Everything temporary (section cache, bake, painted wool, logs) lives in $KNIGHT_WORK and may be deleted at any time.
cd "$(dirname "$0")/../.."; export KNIGHT_WORK=${KNIGHT_WORK:-/tmp/oswald-knight}; mkdir -p $KNIGHT_WORK; W=$KNIGHT_WORK
OUT=${1:-$W/knight.glb}; [ $# -gt 0 ] && shift; [ $# -eq 0 ] && set -- --res 2048 --final --tight --tris 56800; rm -f "$OUT"
art/knight/run.sh > $W/sections.log 2>&1; grep -E "parts|Error|Traceback" $W/sections.log
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P art/knight/build.py -- --bake "$OUT" "$@" > $W/bake.log 2>&1; r=$?
grep -E "tris |MB|WARNING|OVER|MISSING|Error" $W/bake.log | cut -c1-160; [ $r -eq 0 ] && [ -f "$OUT" ] && echo "BAKE OK $OUT $(stat -f %z "$OUT") bytes" || { echo "BAKE FAILED ($r), see $W/bake.log"; exit 1; }
