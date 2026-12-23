#!/bin/zsh
# art/knight/checks.sh [/abs/FILE.glb] : what a finished knight has to pass, 3 to 10 minutes. Without FILE: the delivered one. The plates are those of the sources, so build first
# The poses are always made from the clips that are published right now: they are replaced often, and plates that fit the clips of yesterday say nothing
cd "$(dirname "$0")/../.."; : ${KNIGHT_WORK:?set KNIGHT_WORK to your scratch folder}; F=${1:-$PWD/public/assets/characters/knight.glb}; O=$KNIGHT_WORK/checks; mkdir -p $O; K=art/knight
bl() { /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$@" 2>&1 }
echo "== $F"; node $K/checks/contract.mjs $F; node $K/motion.mjs $KNIGHT_WORK/poses.json > $O/poses.txt || exit 1
{ node $K/checks/engine.mjs $F > $O/engine.txt 2>&1 & bl $K/check.py -- $F > $O/weights.txt; bl $K/poke.py -- > $O/rest.txt; bl $K/checks/knees.py > $O/knees.txt & bl $K/checks/shield.py -- $F > $O/shield.txt & wait }
grep '^ok\|^FAIL\|^messages' $O/engine.txt || echo "FAIL the engine's checks did not run, see $O/engine.txt"
grep 'unweighted' $O/weights.txt | awk '/unweighted 0/ {n++} END {print (n == NR && NR ? "ok   " : "FAIL ") n " of " NR " skinned meshes have full weights"}'
grep '^POKE rest' $O/rest.txt | sed 's/^/     plates that cut each other at rest: /'
awk '/^[A-Za-z]+[.][LR]:.* frames, / {n += $4; m++} END {print (m == 6 && n == 0 ? "ok   " : "FAIL ") "knee lames: " n + 0 " frames through the knee cop, " m + 0 " pairs"}' $O/knees.txt
grep -q 'parts tested' $O/shield.txt || echo "FAIL the shield check did not run, see $O/shield.txt"
grep '^Couter\|^Rerebrace\|^Vambrace\|^Cuff\|^Pauldron\|^Haute' $O/shield.txt | grep -v '^[A-Za-z0-9_]*\.L *\(hit_heavy\|death\|rest\)[^|]*\(|[ ]*\(hit_heavy\|death\|rest\)[^|]*\)*$' | sed 's/^/     through the front of the shield: /' | cut -c1-220
echo "details in $O"
