# Acceptance checklist

Every testable statement of `docs/BRIEF.md`, one row each. `how` says what counts as proof: **run** = a scripted run of the real game (`?dev=1`) that measures it, **look** = a judged picture from the running game, **read** = reading the code is enough.

Checked on 23 December 2026 against the finished game, in both looks wherever a picture counts. `accept C2` = that row of `node tools/qa/accept.mjs --pages 2`: **44 of 44 passed**. Besides these the seven suites of `node tools/tests/run.mjs` (322 checks) and the 81 checks of `node dev/characters.check.mjs` passed.
Pictures: `docs/evidence/moments/NAME.souls.jpg` and `NAME.retro.jpg` (here only `NAME`), film strips `docs/evidence/strips/` (here `strip NAME`), one minute of a fight in each look `docs/evidence/fight.souls.mp4` and `fight.retro.mp4`.

What a script cannot settle is said in the row: nobody has judged the sound by ear, no physical gamepad was connected, and "looks good" is the judgement of the maker.

## The game

| id | requirement | how | status |
|---|---|---|---|
| G1 | A soulslike that consists of fighting one single boss in a dungeon | run + look | ok: `accept F0, F1, F2`: title > entrance > fight > victory or defeat > prompt, one room, one enemy; `title`, `fight_start` |

## Camera

| id | requirement | how | status |
|---|---|---|---|
| C1 | Orbit mode is the default; third person | run | ok: `accept C1`; `orbit` |
| C2 | Horizontal mouse / right stick X rotates around the character, vertical / right stick Y pitches | run | ok: `accept C2`: mouse 20.6° and 1.24 m of height, stick 49.9° and 2.71 m, distance 4.61 m before and after |
| C3 | Orbit camera rotates *only* on player input (walking, attacking, being hit never turns it) | run | ok: `accept C3`: own rotation 0° while walking, attacking and taking 3 hits |
| C4 | Shift or R3 targets a near enemy **in view** and enters target mode; nothing in view: stays in orbit | run | ok: `accept C4`: in front "target", behind the camera "orbit", R3 the same. "Near" never limits: `lockRange` 30 m is longer than the room |
| C5 | Target mode: camera, character and target stay on one line, camera behind the character at a fixed distance | run | ok: `accept C5`: at most 2.2° off the line, 5.25 to 5.34 m; `accept C10`: 5.34 m with his back to every wall and in the corners; `accept C11`: in whole fights the knight is never under the boss bar and never behind the room |
| C6 | Glowing marker on the target | look | ok: `lock` |
| C7 | Middle click / right stick flick switches targets, smooth re-accommodation (no jump between two frames) | run | ok: `accept C7`: chest > head > hips, at most 0.48° per frame of 14° |
| C8 | Shift or R3 again returns to orbit mode, without a jump | run | ok: `accept C8`: at most 0.01° and 0.06 m per frame |
| C9 | The room never hides the knight and never shortens the camera; free view in every corner | run + look | ok: `accept C9`: 0 of 48 views blocked, 4.59 to 4.64 m. The lens may pass a wall: what stands between it and the knight is left out of the picture. Close to a wall the open side is black; `vault`, `fight.souls.mp4` |

## Controls (keyboard + mouse **and** gamepad)

The pad was simulated through the browser's gamepad interface.

| id | requirement | how | status |
|---|---|---|---|
| K1 | RMB / R1 light attack, costs some stamina | run | ok: `accept K1`: costs 32, 100 > 69.6, pad the same |
| K2 | Shift+RMB / R2 heavy attack, costs more stamina | run | ok: `accept K2`: costs 66, 100 > 35.6, pad the same |
| K3 | Holding LMB / L1 raises the shield and drains stamina gradually | run | ok: `accept K3`: 99.3 > 93.8 in 2 s, largest step 0.05, pad the same; `block` |
| K4 | Shift+LMB tries to parry | run | ok: `accept K4`: one parry, no lock |
| K5 | WASD / left stick in orbit mode: towards the stick direction relative to the camera | run | ok: `accept K5`: direction exact to 0°, stick diagonal 45° |
| K6 | WASD / left stick in target mode: backwards, sideways, forward relative to the target, facing it, with matching clips | run + look | ok: `accept K6`: 3.16 m forward, 2.47 m back, 2.76 m sideways, facing him to 0.72°; own clips for every direction: strip `lockmove` |
| K7 | 1 / D-pad Up uses a potion | run | ok: `accept K7`: 200 > 600 health, 5 > 4 potions, keyboard and pad |
| K8 | F1 / Start swaps the graphic style | run | ok: `accept K8`: souls > retro > souls. T does the same, because F1 is the brightness key on most Macs |
| K9 | Shift tap (lock) and Shift+click (heavy, parry) do not trigger each other | run | ok: `accept K9`: heavy [1,0], parry [1,0], tap [0,1] |
| K10 | Context menu, F1 help, middle-click autoscroll and text selection of the browser are suppressed | run | ok: `accept K10` |

## Character

| id | requirement | how | status |
|---|---|---|---|
| P1 | Medieval knight, dark metal full armour, helmet, ragged red cape, sword and shield | look | ok: `over_shoulder`, `run`, `entrance`. Middle colour of the metal in play 48,43,50 (souls) and 68,76,85 (retro) |
| P2 | The sword gleams; swings leave a ghostly, very light blue trail | run + look | ok: `accept P2`: the blade measures at least 118 pixels at 1080p from the player's camera in every gait; `light`, `heavy`, strips `lights`, `heavies` |
| P3 | The sword's glow dimly lights things around it | look | ok, the same picture with and without it: souls x1.39 on 20 % of the picture at rest, x1.65 on 36 % in a swing; retro x1.13 and x1.23 |
| P6 | He has health and stamina | run | ok: 800 health, 100 stamina, two bars (U2) |
| P4 | Up to 5 potions, each restores 50% of health | run | ok: `accept P4`: five drinks of +400 from 800, the sixth does nothing, never above 800 |
| P5 | Each attack spends stamina; stamina recovers all the time, slowly enough to force choices | run | ok: `accept P5`: 12 per second standing, walking and attacking alike; a full bar is one whole light chain, or one heavy and one light blow; 5 swings until he is exhausted; 8.3 s for a full bar |

## Combat rules

| id | requirement | how | status |
|---|---|---|---|
| R1 | A started attack cannot be cancelled (move, block, parry, potion, other attack) until it is finishing | run | ok: `accept R1`: light free after 69 % of the clip, heavy after 80 %, for moving, blocking, parrying and drinking. (A heavy press in the first 0.12 s of a light swing replaces it: that is the chord of Shift and button, paid as one heavy blow) |
| R2 | When it is finishing, a follow-up can be chained | run | ok: `accept R2`: light_1 > light_2 > light_3 > light_1 at 0.56 to 0.59 of the clip |
| R3 | Block negates 75%, the attack follows through (sequence goes on) | run | ok: `accept R3`: 25, 25, 25 of 100 and 50 of 200, his sequence goes on |
| R4 | Parry negates 100%, sparks at the point of impact, the attack sequence is interrupted | run + look | ok: `accept R4`: window of 13 frames, damage 0, he staggers; `parry`, `stagger`, strip `parry` |
| R5 | Failed parry negates 25% | run | ok: `accept R4`: 75 of 100, 150 of 200 |

## Boss

| id | requirement | how | status |
|---|---|---|---|
| B1 | Name "Oswald, Gilded Dark Knight"; twice as tall as the player | run | ok: `accept B1`: 1.59 m and 3.26 m at the head joint, x2.05; the name stands on the bar |
| B2 | Huge black mace, gleams with a golden aura, leaves golden magic glows where it strikes | look | ok: `scar`, `slam`, `drag`, `up`: black head with gilded edges, the glow stays in the floor and cools down |
| B3 | Black metal full armour with spikes; helm with long vertical slits; two glowing red eyes visible through them | look | ok: `boss_face`, `lock`. Middle colour of the metal in play 30,29,33 (souls) and 26,26,34 (retro) |
| B4 | Mace light: one-handed raise while looking at the player, announces the attack | look + run | ok: `accept B4`: 1.15 s in the air, aim exact to 1.5° when it locks; `tel_light`, strip `boss_light` |
| B5 | ...strike down locked in a direction, then waits 0.25 s | run | ok: `accept B4`: turns 0° in the strike although the knight steps aside; 0.22 s of rest |
| B6 | ...steps to the player dragging the mace | look + run | ok: `accept B4`: 1.0 m at close quarters, 6 drag events; `drag` |
| B7 | ...strike up locked in a direction, then a big circle that hits everything around him | run | ok: `accept B7`: 100 in front, left, behind and right; `circle` |
| B8 | ...each of the three deals 100% | run | ok: `accept B8`: 100, 100, 100 |
| B9 | Mace heavy: two-handed raise, slam 200% on anything hit by the mace, golden shockwave 75% | run + look | ok: `accept B8`: slam 200, wave 75; the mace itself from 1.4 to 5.2 m, the wave beyond; `tel_heavy`, `slam`, `wave`, strip `boss_heavy` |
| B10 | Golden Circlet: conjures and shoots three with one hand, one after the other; trails; homing | run + look | ok: `accept B10`: three within 1.5 s, turning 88°, 54° and 103° after the knight; `conjure`, `fly`, strip `boss_circlet` |
| B11 | Circlets: parry negates 100%, block 75% | run | ok: `accept B10`: 75 open, 18.75 blocked, 0 parried |
| B12 | Between attacks he follows the player and applies pressure | run | ok: `accept B12`: from 15 m to 2.4 m in 6 s; `pressure` |
| B13 | Attack choice partly random, partly by distance | run | ok: `accept B13`: at 2.6 m 13 heavy, 22 light, 1 circlet; at 5 m 18 light, 18 circlet; at 9.5 m 10 heavy, 26 circlet |
| B14 | Boss life = 21 hits of the player | run | ok: `accept B14`: dies of the 21st hit |
| B15 | Player life = 8 hits of 100% | run | ok: `accept B15`: dies of the 8th hit |

## UI

| id | requirement | how | status |
|---|---|---|---|
| U1 | Boss bar big, bottom centre, name on top of it | look | ok: `lock` |
| U2 | Player health and stamina top right, stamina below health | look | ok: `lock` |
| U3 | Potion icon with "x5" next to it, lower left | look | ok: `lock`, `drink` (x4 after one) |

## Environment, audio, flow

| id | requirement | how | status |
|---|---|---|---|
| E1 | Old dungeon: stone walls, shackles, jails, torches with enough light, skeletons, cracked skulls | look | partly: shackles, chained and lying skeletons, five jails, a cage, a wall of skulls and torches are all seen from the camera of the player (`cells_left`, `cells_right`, `entrance`), the light is enough everywhere. But only two skulls of the room are *cracked*, and they are so small that nobody will see it |
| E2 | Big enough for both, too small to disengage permanently | run | ok: `accept E2`: 45 s of running away: 9.7 m on average, 10 attacks, 15 hits; floor 21 x 25 m |
| E3 | Vaulted ceilings, irregular stonework, debris, atmospheric light | look | ok: `vault`, `cells_left`, `entrance` |
| A1 | Ominous music during the fight | run (render to file, analyse) | ok, measured on 22 December, not judged by ear: enters with the fight, half of all energy below 200 Hz, -16.7 and -16.9 LUFS, peak -4.3 dB |
| A2 | SFX for hitting, blocking, parrying, potions and the rest; distinct from each other | run | ok, measured on 22 December, not judged by ear: all sounds play in both looks; most similar pairs mace_hit and mace_slam (.34), block and block_heavy (.41) |
| F1 | Player enters the dungeon, then gains control, then the battle starts with music and the boss bar | run + look | ok: `accept F0`: walks in, control after 4.2 s, fight after 8.1 s with the bar; `intro_1` to `intro_4`, strip `intro` |
| F2 | "Boss Vanquished" on victory, "Defeated in Battle" on defeat | run + look | ok: `accept F1, F2`; `victory`, `defeat` |
| F3 | Then a prompt to press a button; pressing it restarts a clean fight, any number of times | run | ok: `accept F1, F2`: Space or the cross of the pad (the player's wish of 23 December, before it was any button); after a victory he keeps control of the knight until then (`tests/flow`); full life, stamina and potions, five rounds, memory constant; `victory_prompt`, `defeat_prompt` |

## Styles

| id | requirement | how | status |
|---|---|---|---|
| S1 | Souls: realistic dark fantasy, dark corners, wear and tear, bloom on magic and gleam, metal reflections and speculars | look | ok: `run`, `cells_right`, `floor`, `boss_face` |
| S2 | Retro: saturated, colourful, pixelated, low-res textures, sprite-based magic, cheap metal tricks | look | ok: 240 lines, saturated, `lock`, `slam`, `wave`, `cells_left`; painted low-res textures in `public/assets/retro`, sprites in `src/vfx/retro/`, painted reflections in `src/render/materials/retro.ts` |
| S3 | Mostly the same assets in both; swap at any moment (also mid-attack, in menus, during the intro), no hitch, no state change | run | ok: `accept S3`: the same fight to the last digit with 10 swaps in it; in real time the longest frame of each of ten swaps 17 ms (`tools/qa/pace.mjs`) |
| S4 | Realistic human proportions in both | look | ok: the same meshes and clips in both; `orbit` |

## Fidelity (final notes)

| id | requirement | how | status |
|---|---|---|---|
| V0 | Visual fidelity is a primary acceptance criterion: polished, convincing dark fantasy with the presentation of a modern indie Soulslike; quality over speed | look | ok in the judgement of the maker, no outside eye has seen it: `run`, `slam`, `boss_face`, `cells_right`, both fights as films |
| V1 | Detailed 3D characters with realistic anatomy, no visible primitives | look | ok: 69 724 and 109 996 triangles; `boss_face`, `over_shoulder` |
| V2 | Bones, skinned meshes, clips, crossfades, state machines | read + run | ok: skinned on one skeleton of 66 bones, 20 and 15 clips; blending in `src/characters/animator.ts`, states in `src/gameplay/player.ts` and `boss.ts` |
| V3 | Original GLB assets authored in Blender, sources included; external assets licensed and credited | read | ok: sources in `art/`, licences in `docs/credits/`, names on the title screen |
| V4 | Overlapping plates, articulated joints, straps, chainmail, fabric, imperfections, ornament | look | ok: `boss_face`, `over_shoulder` |
| V5 | Albedo, normal, roughness and metallic maps in use | read | ok: all 13 materials of the knight and 8 of Oswald's 9 (the ninth is the glow of his eyes), and those of the room |
| V6 | Dynamic shadows, ambient occlusion, colour grading, volumetrics, bloom, atmospheric particles | look + read | ok: `src/render/passes/`, shadow maps for the moon and the two nearest fires (`src/render/rig.ts`), a soft contact shadow under both fighters everywhere else (`src/render/bodies.ts`); `run`, `lock` |
| V7 | Animation communicates momentum, weight, anticipation, impact | look (film strips) + run | ok: strips `boss_light`, `boss_heavy`, `lights`, `heavies`, `mixed`; `accept V7`: the dust of the slam no longer hides the moment to strike back |
| V8 | No placeholder graphics left anywhere | read + look | ok: no TODO, FIXME or placeholder in `src`, `index.html`, `vite.config.ts`; every mesh in every picture is finished |
| V9 | 60 fps at 2560 x 1440 on an M1 Max in both styles | run | ok on the quiet machine: middle frame 16.7 ms and 99 % below 16.8 ms in both looks, longest 33 ms (souls, 4 of 896) and 17 ms (retro). At this size the game lowers the inner resolution of the souls look to 85 % by itself; at 1080p it stays at 100 % |
| V10 | Production build works from `dist/`, download below 120 MB | run | ok: `node tools/qa/dist.mjs`: 113.9 MB, runs from the root of a server and from a folder below it, no missing file, console clean |
| V11 | When in doubt, what is standard for Soulslike games | run + look | ok: lock-on, commitment, stamina, telegraphs, pressure, a second phase, retry. `accept R6`: the first light blow after a parry lands within 0.34 s from every distance. Not tuned: a player who only circles around him wins too often (bots: 90 to 100 %) |
