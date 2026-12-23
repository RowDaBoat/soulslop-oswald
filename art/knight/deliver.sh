#!/bin/zsh
# art/knight/deliver.sh FILE.glb : puts a finished bake into the game. The retro textures follow the atlas of this very file, so both always go together
cd "$(dirname "$0")/../.."; T=public/assets/characters/knight.glb; cp "$1" $T.tmp && mv $T.tmp $T && ls -la $T | awk '{print $5, $9}'
node art/smith/retro.mjs $T --only knight_plate,knight_plate_soft,knight_mail,knight_doublet,knight_cloth_cape,knight_cloth_tabard,knight_cloth_mantle
# the blade and the shield carry the knight's own version of the weapons' pictures (repaint.py), in the retro look as well. The originals stay in art/weapons/retro
cp art/knight/retro/{sword,sword_runes,shield}.png public/assets/retro/ && echo '  retro sword.png sword_runes.png shield.png from art/knight/retro'
