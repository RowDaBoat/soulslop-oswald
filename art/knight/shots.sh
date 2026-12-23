#!/bin/zsh
# art/knight/shots.sh [glb=/abs/file.glb] : the standard pictures of the knight in the game's light, into art/knight/shots/ : hero, details, motion, retro, every clip from the front and from behind (clips_*), and three moments of the real game (game_*)
cd "$(dirname "$0")/../.."; O=art/knight/shots; mkdir -p $O; V=(node art/knight/view.mjs); G=(light=dungeon stack=1 "$@")
$V $O/hero.jpg 1100x1300 2 "idle=.5 q 1.25 .52; idle=.5 bq 1.25 .52" $G
$V $O/details.jpg 640x640 4 "idle=.5 q 3 .84; idle=.5 170:12 5 .88; idle=.5 bq 2.8 .76; drink@.8 -40:0 3 .60; idle=.5 40:15 3.6 .80; idle=.5 -80:20 6 .47 -.33 .1; idle=.5 -30:12 3 .16; idle=.5 bq 2.4 .30" $G
$V $O/motion.jpg 460x560 6 "walk_f+block@.6 q 1.1 .52; run_f@.5 bq 1.05 .52; light_1@.30 q 1 .55; light_2@.3 bq 1 .45; light_3@.5 q 1 .5; heavy_1@.45 q 1 .55; heavy_1@.75 -90:5 1.05 .45; heavy_2@.7 bq 1.05 .5; parry@.2 q 1.1 .52; drink@.8 q 1.1 .55; hit_heavy@.4 q 1.2 .25; death@4.5 0:35 1.1 .1" $G
$V $O/retro.jpg 700x700 4 "idle=.5 q 1.15 .52; idle=.5 bq 1.15 .52; idle=.5 q 2.6 .78; idle=.5 bq 2.4 .76" $G style=retro
row() { local c=$1 y=$2 v t; shift 2; for v in -25:4 155:12; do for t in "$@"; do printf '%s@%s %s 1.2 %s; ' $c $t $v $y; done; done; }        # row CLIP HEIGHT TIMES : the clip from the front, then from behind
$V $O/clips_attacks.jpg 320x320 8 "$(row light_1 .5 .15 .27 .38 .6; row light_2 .5 .15 .27 .38 .6; row light_3 .5 .25 .4 .52 .8; row heavy_1 .5 .3 .58 .73 1.0; row heavy_2 .5 .3 .5 .68 1.0)" $G &
$V $O/clips_move_guard.jpg 320x320 8 "$(row idle .5 0 1; row walk_f .5 .25 .75; row walk_b .5 .25 .75; row run_f .5 .15 .45; row strafe_l .5 .25 .75; row strafe_r .5 .25 .75; row block .5 .1 1; row block_hit .5 .1 .3; row parry .5 .1 .2 .35 .6)" $G &
$V $O/clips_hurt_drink_death.jpg 320x320 8 "$(row guard_break .5 .2 .45 .8 1.1; row drink .5 .3 .6 .8 1.1; row hit_light .5 .1 .2 .3 .45; row hit_heavy .3 .2 .5 .95 1.5; row death .3 .4 .9 1.4 2.6)" $G &
wait
node art/knight/game.mjs $O "$@"
