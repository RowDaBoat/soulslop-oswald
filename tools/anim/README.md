# Animation toolkit

You write combat animation as Python: a few keys for hips, chest, head and feet, and above all **the path of the weapon**. The tool solves arms, legs, spine and fingers,
draws the result, measures whether it is heavy and possible, and publishes it. No Blender window, no waiting: solve, picture and checks take seconds.

One clip = one file: `art/anim/<knight|oswald>/<clip>.py`. Study the two finished ones first: `art/anim/knight/light_1.py` and `art/anim/oswald/mace_heavy.py`.
Files with an underscore are not published. Three of them are examples to look at and to copy: `anim look knight _example_death`, `knight _example_drink`, `oswald _example_kneel`.

## Daily loop

```sh
tools/anim/anim look knight light_1        # contact sheet + arcs and curves + all checks. Open both PNGs, read the checks, fix the worst thing, repeat
tools/anim/anim engine knight light_1      # the same sheet rendered by the game with the real armoured character
tools/anim/anim game knight light_1        # the clip in the running fight, through the player's camera. Before you call a clip done
tools/anim/anim build knight               # publish to public/assets/anims (only changed clips are solved again)
tools/anim/anim verify knight              # plays the published file and compares it with your clips
```

| command | what you get |
|---|---|
| `look who clip` | `*_sheet.png` (q, side, top), `*_arcs.png`, checks |
| `sheet who clip` | sheet only. `--frames 0,8,14-22/2,hit_on,hit_off+3` picks frames, also relative to events. Without it more pictures fall on the fast parts |
| `sheet` or `engine who clip --zoom hand_r:.35` | close-up that follows a bone (metres shown), for grips and fingers |
| `strobe who clip` | every weapon position of the blow in one picture: the best test for arc and spacing |
| `arcs who clip --range 10-40` | weapon path from front, side and top, one dot per frame, speed curves of pelvis, chest, arm, weapon |
| `check who [clip ...]` | checks only. Without a name: all clips |
| `engine who clip` | in the game's renderer. `--light studio`, `--style retro`, `--views q,side,game` |
| `game who clip [clip ...]` | in the running fight: started the way the fight starts it, with crossfade, effects, real camera. Works for all clips, stand-ins too, and does not publish. Starting the game takes 15 to 60 s, so name several clips at once. `--dist 2.6`, `--frames 24` |
| `movie who clip` | mp4 for a person (`--slow 2`) |
| `pose who clip frame` | the pose at a frame (or event name) as a dictionary |
| `test` | does the tool still do what this manual says? 10 to 40 s. For whoever changes the tool, the armour or a weapon |
| `lib [words]`, `lib who name ...` | list the 250 CC0 clips (with length, speed and direction when few match), or draw some of them on our rig |

Views: `q side top front back ql bq low game`. `game` is roughly what the player sees. Pictures land in `art/anim/cache/out/` or in `$ANIM_OUT`. Two people can work at the same time.

## Units

Frames at 60 fps, metres at **human scale** (Oswald is doubled by the game), degrees. Positive is always **right, up, forward**, from the character's own view.

- position `(right, up, forward)`, direction `(azimuth, elevation)`: `(0, 0)` ahead, `(90, 0)` right, `(-90, 0)` left, `(180, 0)` behind, `(0, 90)` up.
- body: `turn` + right, `bend` + forward, `lean` + right.
- Everything is absolute in the space of the character at frame 0. The chest is not relative to the pelvis. The spine in between is filled in.

## A clip

An excerpt of `light_1` that shows the parts. The snap itself is left out, so `check` complains about it with good reason.

```python
from motion import *

def clip(c):
    c.frames(68); c.start()                                   # length, frame 0 = the stance of _stance.py (same as idle)
    c.pelvis.key(10, turn=44, u=-.10, ease='io')              # keys of one channel. Leave out what does not change
    c.chest.key(12, turn=72, lean=9, ease='io')
    c.weapon.key(12, arm=(106, 18, .68), blade=(172, 54))     # where the hand is, where the blade points
    c.step('l', 7, 18, to=(-.15, .59))                        # the left foot leaves the floor at 7 and lands at 18
    c.strike(14, 17, 23).event(43, 'cancel')                  # track_off, whoosh, trail, hit_on, hit_off
    c.finish(travel=(0, .38), chest=3)                        # back in the stance at the last frame, .38 m further. The chest arrives 3 frames early
```

**Body.** `c.pelvis` (r u f turn bend lean, `u` is relative to standing), `c.chest`, `c.head` (turn bend lean). Aim the head at the opponent, it is what makes him look alive.

**Weapon.** `c.weapon.key(at, arm=(az, el, reach), blade=(az, el))`. `arm` goes from the right shoulder to the grip, reach 1 = straight. Or `pos=(r, u, f)` instead of `arm`: use it for
two hands and for hands above the head (azimuth means nothing near straight up). The elbow finds its own way, `swivel=20` lifts it. The cutting edge turns into the swing by itself, `edge=(az, el)`
forces it. The blade tilts up to 34 degrees in the fist, the rest is done by wrist and forearm.

**Shield** (knight). `c.shield.key(at, arm=(az, el), face=(az, el), tilt=0)`: `arm` goes from the left shoulder **to the elbow**, `face` is where the shield looks. `rel='chest'` = as seen from
the chest: use it whenever the body turns, or the arm stays behind.

**Free left hand** (Oswald). `c.left.key(at, arm=(az, el, reach))`, with `fingers=(az, el)` and `palm=(az, el)` when the hand must point somewhere. `c.hand_l.key(at, 'cast')`: `grip fist open relaxed cast
splay flask`. `flask` on `hand_r` also shows the flask instead of the sword in the pictures.

**Second hand on the haft.** `c.haft(26, 162, at=-.17, blend=14, off=11)`: from 26 to 162 the left hand holds the mace .17 m behind the right one. Fingers close by themselves.
`at={26: .30, 50: .30, 62: -.17}` slides the hand along. Leather to hold is around -.17, 0 and +.30, between them are gilded rings. The haft goes on for .30 m behind the right hand: while he lifts, let it pass
outside of the right hip, not through the belly.

**Feet.** `c.step(side, a, b, to=(right, forward), turn=, lift=, land='heel'|'flat'|'ball')`, `c.pivot(side, a, b, turn, heel=)` on the ball, `c.slide(...)` a wanted slide, `c.heel(side, at, deg)`.
Between those the foot is nailed to the floor. Heels rise and the pelvis comes down by themselves when a leg gets too short. `step` also writes the `step_l` / `step_r` event. `c.knee_l.key(at, deg)` + = outward.

**The mace and the floor.** The head (flanges .185, spike up to 1.58 m from the grip) cannot sink into the floor, the tool tilts the haft up instead. `c.weapon.sink = .075` lets it, also as a function of the frame.
`c.weapon.pin(a, b)`: the head stays where it is, only the haft moves. `c.weapon.tow(a, b)`: the head drags along the floor behind the hand.

**Kneeling, falling, lying.** The tool knows the real armour (it reads the published character again whenever he changes) and lays it **on** the floor: hips, knees, feet and helmet come up until the plates touch, long shoes bend at the toes,
hands, elbows, blade and shield stop at the floor. `c.auto_floor = False` switches it off. So:

- Kneel by keys: hips down to `u=-.40`, one foot back with `c.heel('r', 0, 60)`, see `_example_kneel`. On its cop the knee joint rests 9 cm (knight) or 17 cm (Oswald) above the floor, the check says when the hips had to be raised for that.
- Fall with the library, it is hard to do by hand: `death-a` sinks to his knees (from 96) and drops on his face, `death-d` legs give way, falls on his back, `death-c` thrown on his back, `death-b` spins and drops,
  `hit-knockback` thrown on his back and half up again in 48 frames, `kneel`, `fixing-kneeling` (both hands down), `tired-kneeling` (one hand down).
- Key weapon and shield yourself, the library knows neither. Aim low and they come to rest: `blade=(az, 0)` with a horizontal `edge` lies flat, `face=(-90, 86), tilt=60` puts the shield flat over the arm. A palm that lies on the floor points the blade across, not along the forearm.
- `c.between(end=None)`, events `kneel` and `thud`. A dead man lies still: no breath.

**Drinking.** `c.hand_r.key(8, 'flask')` puts the sword away. The mouth of the flask is 8 cm above the grip, `blade` points from the hand to the mouth of the flask: see `_example_drink`.

**Events** drive the rules, sound and effects: `c.event(43, 'cancel')`, with data `c.event(102, 'impact', k='mace_slam')`. All names: `src/core/types.ts`.

- **`cancel` is where Oswald leaves the clip**: he fades into his walk within .4 s, frames after it are never seen. The knight stays in the clip until the player does something. So the pose at `cancel` must already be close to the stance.
- the game fades into a clip in .05 s (hits, parry), .11 s (knight's attacks), .28 s (Oswald's attacks): do not put anything important into those first frames.
- blow: `c.strike(lock, on, off, kind)` writes `track_off whoosh trail_on hit_on hit_off trail_off`. Oswald's kinds are `mace_down mace_up mace_circle mace_slam`, his `impact` carries the same `k`. The slam also needs `shockwave`.
- every clip he acts in: `track_on` while he may turn, `cancel` when something else may start, `chain_open` in the knight's attacks.
- `drag_on` / `drag_off` while the mace scrapes over the floor (sparks and noise), `conjure` / `shoot` with `i=0..2`, `parry_on` / `parry_off`, `drink`, `kneel` `thud` `land` when knee or body hit the floor. Steps come from `c.step`.

**Root motion** follows the pelvis by itself: same start, same end as `travel`, no wobble. `c.root.key(at, r=, f=)` overrides it.

**Momentum.** When he comes in running, the rules let that run die away by themselves, on top of the root motion. `c.momentum(way)` tells the clip how: `way(frame)` = metres so far. Pelvis and `travel` are then what
he does besides, steps are given as he sees them when they land, and a planted foot is carried back with the ground, so it stands still in the game. See `run_attack`, its numbers are those of `CFG.player`.

**Follow-ups.** `c.start(pose_of('knight', 'light_1', 'chain_open')); c.between(start=None)` starts light_2 in the pose where light_1 opens the chain (the root is back at 0). `between(end=None)` for a death.
Also: `mix_pose(a, b, w)`, `mirror_pose(p)`.

**Loops.** `c.loops(n)` instead of `frames`: all keys repeat with period n. Walks also need `speed=` (m/s) and `heading=` (0 ahead, 90 right, -90 left, 180 back), see Walks.

## Timing

A key's `ease` shapes the way **into** it.

| ease | use |
|---|---|
| none | passed smoothly. Extremes stand still |
| `io` | stops at both ends: anticipation |
| `in`, `in3`, `(0, 2)` | accelerates into the key. `(0, 2)` is a free fall, for hips that drop into a blow |
| `slam` | from standstill, as hard as possible, dead stop |
| `out`, `out3`, `snap` | leaves at once, arrives softly |
| `go`, `stop`, `pass` | only one end: starts from rest / comes to rest / runs through |
| `(dep, arr)` | speeds as multiples of the segment's mean speed, `None` = automatic |

`hit=True` stops dead at that key (steel on stone). `ring=(7, .3, 6)` overshoots by 6 units at 7 Hz and settles. `v=0` stands still there.

- **Offsets:** `c.chest.lead(2)` moves a whole channel earlier, `c.weapon.lag(arm=1, blade=2)` later. Better: key hips, chest, arm and blade at different frames.
- **Loose wrist:** `c.weapon.loose(8, .5)` runs the blade through a spring. It lags into every swing and carries past every stop.
- **Life:** `.add(...)` lays curves on top: `breath(amp, period)`, `noise(amp, Hz, seed, win=window(a, b))`, `jolt(at, amp, Hz, damping)` for impacts, `pulse(a, b, amp)`, or any `lambda q: ...` of the frame.
  `c.pelvis.add(u=jolt(102, -.035, 5, .35))`, `c.weapon.add(el=, az=, bel=, baz=)` (b = blade), `c.shield.add(az= el= turn= bend= lean=)`.
- **Moving hold:** `c.chest.hold(20, 34, bend=2)` creeps on by 2 degrees instead of freezing.
- **Another clock:** `c.retime((0, 0), (18, 24), (30, 36))` plays the finished clip on other frames, events included.

## Library motion

```python
w = lib('oswald', 'walk-large').stride(1.9).crouch(.04).turn(chest=6, bend=5).lock_feet()
c.loops(w.n - 1); c.use(w)                         # everything this file does not key itself. Speed, direction and footsteps come along
c.weapon.key(0, arm=(84, -77, .985), blade=(8, -28))
```

`retime((lib frame, frame), ...)`, `stretch(k)`, `cut(a, b)`, `mirror()`, `reverse()`, `exaggerate(pelvis=1.3, chest=1.2, bob=1.4)`, `turn(...)`, `veer(heading)`, `crouch(m)`, `stride(k)`,
`blend(other, w)`, `then(other, fade)`, `loopify(k)`, `soft(sigma)`, `lock_feet()`. Each returns a new one. `c.use(w, parts=['pelvis', 'legs'], w=window(10, 60, 12))` takes only parts of the body and fades them. Footsteps become events.
The library's own feet slide, always end with `lock_feet()`. In attacks some scrape over the floor during the lunge (`foot skates`): `lock_feet(clear=.05)` lifts them. Its sword attacks swing the arm further than a shoulder can and hold the blade loosely: take legs and hips, key the weapon yourself.
When you fade library legs in or out, do it while that foot is in the air, or it slides. Everything called walk, run, strafe or idle is a closed loop already, `loopify(k)` closes anything else.

## Walks

The game moves the character, the clip walks in place: planted feet travel backwards with the ground. The game can make steps 1.3 times longer and 1.9 times quicker than the clip. Beyond that feet slide,
and long before that legs look hurried. So a walk has to be about as fast as the fight, and most library walks are far too slow. These starts are, and `check` finds nothing wrong with them:

| clip | the fight, m/s | start with `lib(c.who, ...` | has |
|---|---|---|---|
| knight `walk_f` | up to 1.8 | `'walk-happy').stride(1.15).crouch(.03)` | 1.56 |
| knight `run_f` | 3.4 to 4.6 | `'jog').stride(.94)` | 4.63 |
| knight `walk_b` | up to 2.6 | `'rifle-run').stride(.85).reverse()` | 2.70 |
| knight `strafe_l` | up to 3.0 | `'rifle-run').veer(-90, hips=-42, chest=-4).crouch(.05).stride(.95)` | 3.01 |
| knight `strafe_r` | up to 3.0 | `'rifle-run').veer(90, hips=42, chest=8).crouch(.05).stride(.95)` | 3.01 |
| Oswald `walk_f` | 1.15 to 1.7 | `'walk-large').stride(1.9).crouch(.04)` | 1.24 |
| Oswald `walk_b` | .35 | `'walk-large').stride(.8).reverse()` | .52 |
| Oswald `strafe_l`, `strafe_r` | .6 | `'walk-large').veer(-90)`, `'walk-large').veer(90, chest=10)` | .65 |

End each with `.lock_feet()`. They are legs, not finished clips: weapon, shield, the weight in the chest, head and breath are yours.

- `veer(heading, hips=, feet=, chest=)`: the legs run somewhere else while the chest keeps looking at the enemy. Hips and chest may differ by about 50 degrees. `reverse()` makes a backpedal.
- `stride(k)` = longer steps, `stretch(k)` = slower ones, both change the speed. `crouch(.03)` when a leg does not reach or a calf jumps. Never `retime` a walk, its feet would slide.
- The library names strafes as the viewer sees them: `strafe-left` goes to **his right**. `anim lib strafe walk run` prints where they really go.
- By hand: `c.loops(84, speed=1.1)`, then `c.step('l', 2, 36, to=(-.16, .49))`, `c.step('r', 44, 78, to=(.18, .47))`. `to` is where the foot lands, seen from him, after that the ground carries it.
  The last step may run over the end of the loop (58 to 86 in a loop of 80). No `c.start()`: it would nail the pose of frame 0 to the stance.
- `anim game` prints what the game measures at the feet and how far it had to stretch the clip.
- `block`, `block_hit` and `drink` are laid over walking legs: only spine, arms and head of them are seen.

## Checks

`ERROR` must go. `look` needs a look and may stay if the picture is good. `clean` is the goal, both proof clips are.

| line | meaning, target |
|---|---|
| foot slide | planted feet move less than 1.2 cm |
| foot skates | it touches the floor and moves although no step or contact says that it stands |
| walks | speed and direction, and how much faster the fight walks: above 1.6 times the legs hurry, above 2.4 the feet slide |
| balance when slow | whenever he is almost still, body and mace together stand over the feet. During a blow he may fall |
| body: pushed with .. g | legs in armour push about 1 g, 1.5 is the limit. Start the hips earlier, stop them later |
| pushes against nothing | he brakes or accelerates with no foot on the other side. Brake only once the front foot stands |
| strike | how many frames hold the middle 80 % of the arc (the knight: 4 to 6, a snap. The mace: 8 to 15 for half a turn), how long the weapon stood still before, how long it swings out |
| Peaks | the knight: in the order pelvis, chest, arm, weapon. The mace takes Oswald along: his hips are on their way when it starts, chest and arm may arrive with it or after it |
| wrist cannot hold | forearm and blade are closer than 30 degrees. Lower the hand or raise the tip |
| twist, limits | joint limits. Usually the blade asks for a turn of the wrong side: put a breakdown key in between |
| jumps | a joint accelerates in a single frame. Two keys are too close, or more than about 150 degrees apart |
| cuts into, goes through | weapon against body, shield, floor |
| in the floor | measured on the real armour, spikes left out. Up to 2.5 cm is fine, thigh plates hang loose and may go 6 |
| raised by themselves | the hips you keyed were too low for the armour |
| hand opens | right hand with a weapon in it, knight's left hand with the strap of the shield: always closed |
| flask | its mouth within 7 cm of the visor at `drink`, belly up |
| events | unknown names, pairs that do not close, a blow without its kind, a scrape without `drag_on`, `impact` above the floor |
| start / end to idle | below 6 degrees and 8 cm, or say `between(...)` |

A second opinion on the published files: `node dev/characters.check.mjs clips` (the characters team, 20 s).

## Publishing

`build` solves what changed (a clip is re-solved when its file, `_stance.py`, a clip or library file it uses, or the solver changes, and clips that touch the floor also when the armour changes), thins the keys (what the game plays stays within .1 degree and 1 mm of what you see, fingers .3), packs with meshopt. One changed clip takes 1 to 3 seconds on a quiet machine.
Clips you have not made yet come from `art/anim/placeholder/` and are listed under `placeholder` in the JSON. As soon as `<clip>.py` exists it takes over. Helper bones are never keyed.
`weapon_r` is keyed (the haft tilts in the fist).
If one clip has a mistake, nothing is published and you get the line. If the skeleton or a weapon in `public/assets/characters/` stops matching the sizes in this tool, every command starts with an `ERROR` that says so.

## What makes it heavy on these rigs

1. **The weapon is late.** Hips move first, chest 1 to 3 frames later, then the arm, then the blade. In `light_1` the hips drive forward from frame 6 while the blade still sinks back until 15.
   In `mace_heavy` the hips fall forward from 80 on, the mace still sinks back until 86 and comes over from there. All at the same frame looked like a falling plank: give the turn and bend of hips and chest an earlier key or a softer arrival (`ease=(.4, .9)`).
2. **Stillness before speed.** The weapon hangs for 3 to 8 frames at the back of the wind-up, never frozen: it still sinks 5 to 10 degrees. Then the arc of the sword is over in 6 frames.
   Key a snap with three close keys, 2 frames apart (17, 19, 21 in `light_1`), the last one before the hit almost straight-armed. Still too long? The first frames creep: leave the blade further behind in the first key after the hang while the hands already move.
   **The mace does not snap.** In 5 frames from the top to the floor it was a stick, and nobody could see it fall. It needs 12 to 15, each a little faster than the one before, and is fastest when it lands: keys 4, 5, 4 and 3 frames apart (85.5, 89.3, 94.7, 98.7, 102 in `mace_heavy`). The player parries what he sees begin.
3. **The mace pulls the arm straight.** Reach .93 to .985 whenever it hangs or is lifted. A bent elbow turns it into foam.
4. **Lifting is work.** He bends down to it, levers the head up with long arms and low hands, leans **back** against it (pelvis f negative, chest bend negative). Let the load win once: in `mace_heavy` it stalls at
   frames 37 to 45, he gets under it, then it goes up. Without that hitch it was a broomstick.
5. **Drop the hips, not only the arms.** `c.pelvis.key(102, f=.31, u=-.28, ease=(0, 2))`: 25 to 30 cm down, arriving with the weapon. The stamping foot lands 5 to 7 frames **before** the impact.
6. **The mace stops dead, he does not.** `hit=True` on the mace, body and head fall on for 3 to 9 frames, `jolt` on pelvis, chest and head one frame apart.
7. **Slow recovery, in steps.** After the blow hold low for 5 to 10 frames (with drift), lift the hips, then the chest, the head last, and let the weapon arrive after the body. Recovery takes longer than the whole attack.
8. **Feet tell the weight.** Weight onto the back foot in the wind-up, the front foot lands with (knight) or before (Oswald) the hit, the back foot turns on its ball and pushes. Feet that stay put look like a puppet.
9. **Compare with the game's camera.** The player sees Oswald from below and the knight from behind. A wind-up must be readable as a silhouette there: weapon away from the body.

## Pitfalls

- Haft and forearm never form one line, 30 degrees is the least. In front of the body: hands low, tip up.
- In a front lift the head of the mace cannot hang below the line of the arm. Keep it on the floor until it is levered up.
- Consecutive blade keys less than 150 degrees apart, otherwise it takes the short way round, possibly through him. Look at `top` in the arcs.
- `slam` always starts from standstill. For the last key of a swing that is already running use `ease=(None, 1.3), hit=True`.
- The front foot must land at stance + travel, or it slides in `finish`. A stance wider than about .85 m pulls the pelvis down.
- Lift the back foot before the hip is overstretched, else the heel shoots up.
- `finish(pelvis=12, chest=8)`: the body arrives before the weapon. All at once looks like a machine being switched off.
- Do not judge from the sheet alone. Strobe for the arc, engine for armour: plates hide small motion, so exaggerate chest turn and lean by a third.
