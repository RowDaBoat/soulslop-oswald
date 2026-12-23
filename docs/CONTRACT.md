# Oswald, Gilded Dark Knight: production contract

One boss fight in a Gothic dungeon. Browser, TypeScript, three.js r188 `WebGPURenderer` + TSL. Two hot-swappable looks.
**Visual fidelity is the first acceptance criterion**: the target is a polished modern indie Soulslike, not a tech demo.
The full brief is in `docs/BRIEF.md`. Shared TypeScript contracts are in `src/core/{types,events,config}.ts`.

## 1. Art direction

**Place.** The undercroft of an abandoned Gothic priory turned prison. Ribbed stone vaults on clustered piers, iron-barred cells in the side
walls, shackles, hanging chains, skeletons, cracked skulls, wet broken flagstones, rubble, guttering torches. An oculus in the vault lets one cold
shaft of moonlight fall on the middle of the floor. Dark corners stay dark.

**Souls look.** Realistic dark fantasy. Cold blue-grey moonlight and ambient against warm orange fire, deep but readable blacks, worn metal with
bright edges, dust in the air. Colour is rationed: the knight's **torn red cape**, his sword's **very light blue** ghost light, Oswald's **gold**
magic and **red** eyes. Everything else is stone, iron, leather and bone.

**Retro look.** A colourful 1997 arcade/console game made from the same meshes and animations: about 240 lines, chunky pixels, low-res
nearest-filtered textures, vertex-lit colour, fake sphere-map chrome on armour, alpha-blended sprite effects, ordered dithering, saturated purple/teal
stone, hot orange fire, cyan sword, bright gold magic. Joyful, crisp and readable, never just "the dark look but blurry".

**The knight (player).** About 1.9 m in a helm. Late-15th-century full plate in dark gunmetal with worn bright edges, closed visored helm, gorget,
layered pauldrons with a raised haute-piece, fluted cuirass, articulated lames at elbow, hip, knee and foot, mail in the gaps, leather straps and
buckles, a torn red cape with a mantle at the shoulders, torn red cloth at the waist. Arming sword with faintly glowing light-blue fuller. Battered shield.

**Oswald (boss).** Same skeleton, heavier body, shown at twice the size (`CFG.bossScale`). Black full plate with **spikes**, gilded trim and engraving,
helm with **long vertical slits** and **two glowing red eyes** behind them, massive layered spiked pauldrons, torn black cloth. A **huge black flanged
mace** with a golden aura. Regal, ruined, terrifying.

Proportions are human and realistic for both. Nothing may read as assembled from spheres, boxes and cylinders.

## 2. Conventions

- Metres, seconds. three.js: Y up, characters face **+Z** at yaw 0. Blender: Z up, characters face **-Y**. Left/right are the character's own.
- The entrance is at -Z, the altar end at +Z. The player spawns facing +Z, the boss facing -Z.
- Both characters are authored at **human scale**. Oswald gets `root.scale = 2` at runtime, so gameplay distances for him are doubled.
- 100 damage = "100%". Knight 800 hp, Oswald 2100 hp, a light attack deals 100.
- glTF binary, metal/rough PBR, meshopt-compressed is fine (`MeshoptDecoder` is set up everywhere), textures WebP or PNG inside the GLB.

## 3. Skeleton (never rename, never re-rest)

`art/base/{knight,oswald}_base.blend` hold the rig `Rig` (66 bones, UE-style names), the skinned `Body` and MakeHuman's `Tights` and `Skirt` helper
surfaces. Joint positions are in `art/base/*_joints.json`. Rest pose is an A-pose. Everything is built and skinned against these files.

`root > pelvis > spine_01 > spine_02 > spine_03 > neck_01 > head`, `clavicle > upperarm > lowerarm > hand > {thumb,index,middle,ring,pinky}_0{1,2,3}`,
`thigh > calf > foot > ball`, suffix `_l` / `_r`.

**Armour is rigid.** Bind each plate 100% to one bone. Only the mail/cloth/leather underlayer is smooth-skinned. Plates that bridge a joint are bound to a
**helper bone**, which clips do *not* animate. The runtime sets it each frame to `slerp(rest, driver's rotation relative to its rest, k)`:

| helper | parent | sits at | driver | k | carries |
|---|---|---|---|---|---|
| `pauldron_l/r` | clavicle | shoulder | upperarm | 0.55 | pauldron, upper lames |
| `couter_l/r` | upperarm | elbow | lowerarm | 0.5 | elbow cop and wing |
| `poleyn_l/r` | thigh | knee | calf | 0.5 | knee cop, its lames |
| `tasset_f_l/r` | pelvis | hip | thigh | 0.6 | front tassets |
| `tasset_b_l/r` | pelvis | hip | thigh | 0.35 | rear/side hip plates |

**Sockets** (non-deforming bones). `weapon_r`, `weapon_l`: in the fist, local **+Y** from grip to tip, local **+X** out over the knuckles (cutting edge).
`shield_l`: on the back of the left forearm, local **+Y** = shield's up, local **+Z** = shield's face normal.
Weapons are separate nodes in the character GLB, bound rigidly to these sockets: `Sword`, `Shield`, `Mace`. Each has empties `*_base` and `*_tip`
(`Sword_base`, `Sword_tip`; for the mace `Mace_base` = haft end by the hands, `Mace_tip` = centre of the head) that define the hit segment and the trail.

Agreed sizes, human scale, measured along the socket's +Y from the socket: `Sword_base` 0.10, `Sword_tip` 0.92 (pommel at -0.13). `Mace_base` 0.10, `Mace_tip` (head centre) **1.15**, head about
0.32 across, haft continues to -0.28 behind the grip so a second hand fits at -0.18 or at +0.30. Oswald's doubled mace is therefore about 3 m long. Shield about 0.60 wide, 0.82 high, slightly curved.
The knight GLB also has a `Flask` node on `weapon_r` (a small glass and brass flask with glowing amber-red liquid). It is hidden normally; while drinking the runtime hides `Sword` and shows `Flask`.

**Cloth.** Meshes named `Cloth_*` are simulated by the runtime. Each is one clean grid with a single UV island covering 0..1: `u` = column, `v` = row, `v = 1` is the
pinned top row (three.js/Blender UV, v up). The object carries custom properties `cols` and `rows` (vertices). The top row's skin weights say what it hangs from. Tears are
modelled with an alpha-masked texture (`alphaMode: MASK`), double sided. Cape about 15 x 22 vertices, others smaller. The runtime smooths it when drawing.

## 4. Characters and clips

`public/assets/characters/{knight,oswald}.glb` = meshes + skeleton, no clips. `public/assets/anims/{knight,oswald}.glb` = skeleton + clips only,
`public/assets/anims/{knight,oswald}.json` = `ClipLibrary` (see `types.ts`): duration, loop, natural speed, events.
Code must read timings from the JSON, never hard-code them.

Clips are 60 fps. Locomotion is in place, `speed` = ground speed in m/s *at human scale* (multiply by the character scale). Everything else may move the `root`
bone: that is root motion, extracted by the runtime and applied by the controller with collision. Every non-loop full-body clip starts and ends near the `idle` pose.

| Knight | notes |
|---|---|
| `idle` `walk_f` `walk_b` `run_f` `strafe_l` `strafe_r` | sword low, shield ready. Loops |
| `light_1` `light_2` `light_3` | combo, each flows into the next from `chain_open` |
| `heavy_1` `heavy_2` | slower, bigger, more lunge |
| `block` (loop, upper) `block_hit` (upper) `guard_break` | shield up; jolt; guard smashed open |
| `parry` | quick shield sweep, window `parry_on..parry_off`, about 0.2 s, early |
| `drink` (upper) | event `drink` when the flask takes effect |
| `hit_light` `hit_heavy` `death` | stagger; knocked down and back up; collapse |

| Oswald | notes |
|---|---|
| `kneel` (loop) `rise` | waiting before the altar, leaning on the mace; stands up |
| `idle` `walk_f` `walk_b` `strafe_l` `strafe_r` `turn_l` `turn_r` | heavy, mace carried in the right hand |
| `mace_light` | one clip: raise with one hand while looking at the player (telegraph), strike down (`mace_down`), **hold 0.25 s**, step in dragging the mace, strike up (`mace_up`), full circle (`mace_circle`), recover |
| `mace_heavy` | raise with **two hands** (long telegraph), slam (`mace_slam`), `shockwave` at the impact, mace stuck for a moment, recover |
| `circlet` | free left hand: conjure, throw, three times (`conjure`/`shoot` with `data.i` 0..2) |
| `stagger` `death` | parried, reeling, open; collapse |
| `roar` | once, below half of his life: draws breath, `whoosh` where the roar begins, `impact` (`mace_down`) where the mace meets the floor beside him, `cancel` |

`track_on`/`track_off` bound the time the attacker may turn. At a strike the direction is locked. `hit_on` for Oswald carries `data.k` = the attack kind.

## 5. Arena

About 21 x 25 m of clear floor, vault 10 to 12 m high. Piers and cells sit in the walls so nothing on the floor can hide the player for good.
`public/assets/env/arena.json` = `ArenaData`. `public/assets/env/dungeon.glb` = everything static. Lighting is prebaked in Cycles and combined with real-time lights:

- `TEXCOORD_0` tiling UV, `TEXCOORD_1` lightmap UV (static meshes that are lightmapped).
- `env/lm_direct.webp` (sRGB off): **R** = fraction (0..1) of all torch light that reaches the texel, i.e. soft shadows from the fires, **G** = same for the moon, **B** = ambient occlusion.
- `env/lm_indirect.hdr`: RGB indirect diffuse irradiance, linear, at the intensities of `arena.json`.
  Units: lights follow three.js physical units. A torch of `intensity` I (candela) is a Blender point light of `4*pi*I` watts with a radius of about 0.12 m, the moon's intensity is a Blender sun strength 1:1.
  `lm_indirect` stores the outgoing radiance of a white diffuse surface (exactly what a Cycles *Diffuse, indirect only, no colour* bake gives), so runtime adds `albedo * value`.
- `env/reflection.hdr`: equirectangular 1024 x 512 from the arena centre at 1.7 m, used for metal reflections.
- Runtime, arena materials: `albedo * (sum of torch lights evaluated with the normal map * R + moon * G * dynamic shadow + indirect) + specular of the same lights * the same masks`.
  Arena and characters use separate light sets (`material.lightsNode`, `light.colorNode` can carry the mask).
- Objects that repeat (bars, chains, skulls, bones, rubble) are instanced (`EXT_mesh_gpu_instancing`) or share meshes.
- `env` nodes named `Flame_*` are empties where vfx puts fire. They match `arena.json` torches.

## 6. Modules

| owner | files | public API |
|---|---|---|
| render | `src/render/**`, `src/arena/**`, `dev/viewer.*` | `createRenderStack(): IRenderStack`, `loadArena(w): Promise<IArena>` |
| characters | `src/characters/**`, `dev/characters.*` | `loadCharacter(id, w): Promise<ICharacter>` |
| gameplay | `src/core/**`, `src/gameplay/**`, `src/main.ts`, `tools/tests/**` | `startGame(el): Promise<World>` |
| vfx | `src/vfx/**`, `public/assets/vfx/**`, `dev/vfx.*` | `createVfx(): IVfx` |
| audio | `src/audio/**`, `public/assets/audio/**`, `art/audio/**` | `createAudio(): IAudio` |
| ui | `src/ui/**`, `index.html`, `public/assets/ui/**`, `dev/ui.*` | `createHud(): IHud` |
| dungeon art | `art/dungeon/**`, `public/assets/env/**` | files of section 5 |
| animation | `tools/anim/**`, `art/anim/**`, `public/assets/anims/**` | files of section 4 |
| character art | `art/smith/**`, `art/knight/**`, `art/oswald/**`, `public/assets/characters/**`, `public/assets/retro/**` | files of section 3 and 4 |

Every part is made by its factory. Whoever replaces one keeps the signature.
Gameplay emits events (`events.ts`), presentation reacts. Presentation never changes gameplay state.

**Materials.** `render.adopt(root, role)` turns every glTF material into two node materials and keeps both. The material **name** is the key:
`/assets/retro/<name>.png` (at most 128 px, art-directed, saturated) is the retro albedo; without that file one is derived from the souls albedo.
Material extras understood: `retroTint: [r,g,b]`, `chrome: 0..1` (fake metal in retro), `glow: "blue" | "gold" | "red" | "fire"` (emissive that vfx/render may pulse).

**Swap rule.** Both looks are built and compiled at load. Pressing F1 may only flip visibility, materials, uniforms and the active pipeline: no loading, no compile hitch (< 50 ms).

**URL switches.** `?dev=1` exposes `window.__game`, `?skip=1` goes straight to the fight, `?style=retro`, `?quality=low|medium|high`, `?passive=1` boss does not attack, `?manual=1` the loop only advances through `__game.step(n, dt)`.
`window.__ready = true` once the first real frame is on screen, on every page.

## 7. Budgets (M1 Max, 2560 x 1440: 60 fps in souls, more in retro)

Knight 70k triangles, Oswald 110k, dungeon 600k visible. About 250 draw calls. Character textures 2048 (Oswald's main set may be 4096). Whole download under 120 MB. No per-frame allocations in hot paths.

## 8. Tools

- `node tools/shot.mjs --url "/dev/viewer.html?model=/assets/characters/knight.glb&view=q&light=dungeon" --out a.png` in-engine screenshot (real GPU). `--jobs file.json` for several at once, `--eval` to run code first.
- `tools/lib/browser.mjs` for custom browser tests.
- `/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --disable-autoexec -P tools/blender/sheet.py -- in.glb out.png [--views ..] [--zoom ..] [--anim name --frames ..]` contact sheets of models and motion.
- `tools/anim/retarget.py` CC0 library motion onto our rigs. `tools/glb-unpack.mjs` removes meshopt compression so Blender can import.
- `npx tsc --noEmit` type check. Blender is 5.1 (Python 3.13, numpy, no scipy/PIL). `ffmpeg` and `sharp` (node) are available for images.

## 9. Added later

- **Endings.** `src/core/config.ending.ts` holds the timeline of victory and defeat in wall seconds. Flow, vfx, hud and audio read it, nobody keeps a copy.
- **Player settings.** `src/core/settings.ts`: volume, mouse speed, inverted pitch, picture quality. The hud writes, input / audio / render read. Kept in localStorage.
- **Failures.** Gameplay emits `failure`, the hud says it in plain words over everything. Nothing may end in a black picture.
- **Second phase.** `boss:phase` is sent when Oswald's gesture for it begins (clip `roar`, if the library has it), not at the blow.
- **The lens may leave the room.** Camera distance is fixed as the brief asks. The arena hides the side of the room the lens stands behind (`src/arena/cutaway.ts`), everything that belongs to that side goes with it: ask `arena.isCut(x, z)`.
  The dungeon's node names carry the side (`_en _es _wn _ws _n _s _floor* _vault`), keep them.
- **Contacts in retro.** `character.showNow()` at a hit, an impact, a parry.
- **Looks are compiled one after the other.** `render.precompile(style)` before the title for the visible look, during the title for the other one. `isReady(style)`. An early F1 emits `style:wait` and follows as soon as it can. With `?manual=1` both are ready before `__ready`.
- **Sub-folders.** Every path of an asset starts with `import.meta.env.BASE_URL`. The game must run from any folder of any static host.
