#!/bin/zsh
# Oswald from nothing to the finished asset:
#   zsh art/oswald/make.sh WORK_FOLDER [--fast] [--clips FOLDER] [--put | --only-put]
# WORK_FOLDER   about 1 GB of caches, can be deleted afterwards. WORK_FOLDER/fin/oswald.glb is the result
# --fast        keeps the meshes of the last run and starts with the finish (enough after changes in paint.py, mail.py, cloth.py, finish.py)
# --clips       clips that are not published yet (FOLDER/oswald.glb and .json) are filmed as well. The animation tool lays him on the floor with the armour that is in place, so a new armour changes `death` a little:
#               build, --only-put, let the tool write its clips to a folder (tools/anim/export.py: publish('oswald', to=FOLDER)), then --fast --clips FOLDER. The result fits before and after the clips are published
# --put         puts the result in place: public/assets/characters/oswald.glb and the pictures of the 1997 look in public/assets/retro
# --only-put    builds nothing, only puts the last result in place (after you have looked at it: portrait.mjs --glb WORK_FOLDER/fin/oswald.glb)
# Two Blender processes at most. 12 minutes on a free machine, up to an hour on a busy one. Most of it is the film that finds out what is ever seen (hidden.py) and the bake.
# The game mesh is built 1.66 times finer (scalloped borders finer still, see CURVED in forge.py) than the budget allows, then reduce.py leaves out every vertex that hardly changes an outline. WORK_FOLDER/fin/low holds what is left, one file per module, for look.py and clash.py
# To look and to measure: portrait.mjs (pictures in the running game, any clip, side and look), engine.mjs --play (cloth in motion, other cloth values live), clash.py (plates that pass through each other in the clips, --gap 10: how near thorns and horns come),
# restless.mjs (does the cloth hang still when he stands), tint.py (brightness of every piece in the finished pictures). Pictures of others that are corrected here: remace.py (the mace). orn.py draws lib/orn.png, the ornaments of the borders
set -e; cd ${0:A:h}/../..; [[ -z $1 || $1 == --* ]] && { sed -n 2,13p $0; exit 1 }
W=${1:A}; shift; B=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}; PY=${BLENDER_PYTHON:-/Applications/Blender.app/Contents/Resources/5.1/python/bin/python3.13}; mkdir -p $W/coarse $W/dense $W/fin; O=" $* "; X=(); [[ $O =~ ' --clips ([^ ]+) ' ]] && X=(--clips ${match[1]:A})
run() { print "$(date +%T) $1"; local log=$W/$1.log; shift; $B -b --factory-startup -P "$@" > $log 2>&1 || { tail -30 $log; exit 1 }; ! grep -q '^Traceback' $log || { grep -A30 '^Traceback' $log; exit 1 } }
if [[ $O != *" --only-put "* ]]; then
  if [[ $O != *" --fast "* ]]; then
    run game_mesh art/oswald/build.py -- --finer 1.66 --cache $W/coarse & a=$!
    run sculpt art/oswald/build.py -- --dense .0022 --cache $W/dense & b=$!
    wait $a; wait $b
  fi
  run finish art/oswald/finish.py -- --coarse $W/coarse --dense $W/dense --work $W/fin $X; grep -E 'body|DONE|never seen|reduced' $W/finish.log; $PY art/oswald/retro_cloth.py
fi
if [[ $O == *" --put "* || $O == *" --only-put "* ]]; then
  T=public/assets/characters/oswald.glb; [[ -s $W/fin/oswald.glb ]] || { print "no $W/fin/oswald.glb"; exit 1 }; cp $W/fin/oswald.glb $T.new; mv $T.new $T; node art/smith/retro.mjs $T
fi
print "$(date +%T) done"; ls -l $W/fin/oswald.glb
