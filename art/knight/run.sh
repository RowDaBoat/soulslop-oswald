#!/bin/zsh
# builds changed sections in parallel (they are cached), then runs build.py with the given arguments:  art/knight/run.sh [build.py options]
cd "$(dirname "$0")/../.."; BL=/Applications/Blender.app/Contents/MacOS/Blender
q() { grep -vE '^[0-9][0-9]:|^Blender|^$|Deprecation|use_nodes' }
for g in helm,cloth,gear arms,under torso,legs,hands; do $BL -b --factory-startup --disable-autoexec --python-exit-code 1 -P art/knight/build.py -- --only $g --cache-only 2>&1 | q & done; wait
if [ $# -gt 0 ]; then $BL -b --factory-startup --disable-autoexec --python-exit-code 1 -P art/knight/build.py -- "$@" 2>&1 | q; fi
