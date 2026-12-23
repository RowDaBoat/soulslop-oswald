# SMITH: from plates to a finished game asset

| file | what it does |
|---|---|
| `smith.py` | build plates on the anatomical body (`plate`, `lames`, `rivets_at`, `mirror`, ...) |
| `materials.py` | the procedural materials: forged, worn, dirty |
| `bake.py` | .blend in, `public/assets/characters/<id>.glb` out: UVs, packing, baking, export, checks |
| `packer.py` | packs the UV islands (called by `bake.py`) |
| `pack.mjs` | puts the textures into the GLB, checks triangles and contract nodes (called by `bake.py`) |
| `retro.py` | paints the 32 to 256 px textures of the 1997 look (called by `bake.py` and `retro.mjs`) |
| `retro.mjs` | paints them for **any finished GLB**, also one that did not come out of `bake.py` |
| `detail.py`, `lib/` | tiling maps drawn with numpy: scratches, ornaments, mail, weave |
| `example.py` | the worked example below |

## Worked example

```sh
B=/Applications/Blender.app/Contents/MacOS/Blender
$B -b --factory-startup -P art/smith/example.py -- /tmp/example.blend                     # breastplate, plackart, belt, pauldrons, cape, sword, shield, flask
$B -b --factory-startup --disable-autoexec -P art/smith/bake.py -- /tmp/example.blend --id example --no-retro --out public/assets/characters/_example.glb
# look at it: "http://localhost:5173/dev/viewer.html?model=/assets/characters/_example.glb&light=dungeon&view=q"       # delete _example.glb afterwards
```

The part that matters in `example.py`:

```python
from smith import *
B = Body('knight'); T = B.torso()
plate('Breast', T, (-90, 90), (1.10, 1.42), 'spine_03', band=.016, roll=.0042, rivets=dict(sides='aA', every=.05, inset=.024),
      mat='steel', props=dict(trim=.016, orn='scroll'))                    # gilded border, chased with foliage
plate('Plackart', ..., mat='dark', props=dict(etch=.8, wear=1.3))          # blackened, etched, battered
plate('Belt', ..., mat='leather')                                          # stitches along both edges come by themselves
```

For the real thing:

```sh
... -P art/smith/bake.py -- path/to/guard.blend --id guard                                   # preview: half size, few samples. Writes public/assets/characters/guard.glb
... -P art/smith/bake.py -- path/to/guard.blend --id guard --mode final                      # 2048 atlas, weapons 1024
... --only sword,flask      bake these again, keep the rest of the last run
... --res plate=4096        other sizes (one number = all)
... --work DIR              where the PNGs go (default: /tmp/oswald-bake/<id>_<mode>)
```

**Careful:** `--id knight` and `--id oswald` would write over the finished models, which are made by `art/knight/build.py` + `deliver.sh` and `art/oswald/finish.py`. Try things with `--out`.

Time: a preview of the example needs about 20 s of processor time, Oswald in final mode with a 4096 atlas (122 000 triangles) 220 s. Measured next to ten other bakes: 2 to 6 minutes and 25 minutes of real time. It was never measured on a quiet machine, the graphics part comes on top of the processor time.

### Retro textures of a finished GLB

```sh
node art/smith/retro.mjs public/assets/characters/knight.glb                                # writes public/assets/retro/<material name>.png
... --only knight_plate,knight_mail     just these          ... --size 256   other size (default 256 for plates, 128 for the rest, 32 for the mail tile)
```

**Run it again after every new bake**: the textures follow the UV atlas of that very file. `art/<any folder>/retro/<material name>.png` (hand-made) wins over the painted one.
It guesses steel, black steel, gold, leather and red cloth from the maps, paints light from above, edge lines and dark gaps, and maps everything to ramps of six colours (`RAMP` in `retro.py`).
A pipeline that knows its materials calls `retro.paint(base, orm, mask, size, cls=..., light=..., edge=..., normal=...)` itself, `cls` = `retro.cls_id('steel')` and so on per texel (`art/knight/finish.py` does that).
Red and brown ramps are dark on purpose, torch light in the retro shader pays with brightness and would turn them orange.

## What the .blend must contain

* `Rig` in its rest pose. Every visible mesh is exported. Hidden from render, or a name starting with `_`: left out.
* Plates made with `smith.plate` need nothing else. Other meshes work too: without a UV map they are unwrapped automatically (smart project), ornament bands need `smith.plate`.
* Each object has one material per part, named after the table below. `steel.001`, `steel@x` count as `steel`. Quick-look materials of `smith.py` are replaced.
* Skin: vertex groups as usual, one group with weight 1 for a plate.

**Sets.** Objects are joined into few meshes, each with its own atlas: everything rigid or leather -> `plate`, all-mail meshes -> `mail` (tiling, no atlas), objects called
`Sword*`, `Shield*`, `Mace*`, `Flask*` -> one small atlas each, every `Cloth_*` alone. `o['set'] = 'under'` moves an object into any other set (a new name makes a new atlas).

### Materials

| name | | name | |
|---|---|---|---|
| `steel` | gunmetal, planished, worn bright on edges | `leather`, `leather_black` | creased, rubbed pale at edges, stitched |
| `dark` | blackened steel, scratches show the metal | `cloth_red`, `cloth_black` | heavy wool, stained, wet hem |
| `iron` | rough, pitted, rusty | `mail` | interlinked rings, tiling |
| `gold`, `brass` | solid gilding, or worn yellow metal | `wood`, `bone`, `glass`, `black` | `black` = the dark inside of a helm |
| | | `glow_blue`, `glow_red`, `glow_gold`, `glow_fire` | emission, `extras.glow` for the engine |

### Custom properties (`props=dict(...)` of `plate`, or `o['wear'] = 1.3` on any object)

| property | default | |
|---|---|---|
| `trim` | 0 | width in metres of the gilded border. Best equal to `band` |
| `orn` | none | pattern chased into it: `scroll leaf thorn rune braid rope gothic lozenge` |
| `etch` | 0 | 0..1, etched tendrils over the whole plate |
| `wear` | 1 | bright edges, dents, scratches. 0.5 parade, 1.5 veteran |
| `grime`, `rust` | 1 | dirt and rust in recesses |
| `density` | 1 | share of texels compared to its size. 1.4 for the face of the helm, 0.6 for hidden backs |
| `seed` | from the name | 0..1, another random pattern |
| `tear` | .3 on cloth | how ragged the lower hem of a `Cloth_*` is |
| `ao_scale` | 1 | size of the occlusion shadows, 1.6 for Oswald |
| `set` | see above | |
| `baked` | | brings its own textures, see below |

### Weapons, cloth, own textures

* Model weapons in world space at their socket (`example.py` has `at(bone)`), or at the origin in socket space (+Y from grip to tip) with `o['space'] = 'socket'`. `Sword*` and `Mace*` and `Flask*` hang on `weapon_r`, `Shield*` on `shield_l`. Empties `Sword_base`, `Sword_tip`,
  `Mace_base`, `Mace_tip` are taken over, or placed at the agreed distances if they are missing.
* `Cloth_*`: one grid, one UV layer covering 0..1, `v = 1` at the pinned row, `o['cols']`, `o['rows']`. Alpha comes from the tears. Double sided.
* `o['baked'] = 'art/weapons/tex/sword.json'`: the set keeps its first UV layer and its material names, textures come from that file: `{"materials": {name: {"files": {"base", "normal", "orm", "emit"}, "alpha", "alphaMode", "extras", "double", "emissive"}}}`.
  Retro versions are copied from `<folder of tex>/../retro/<material>.png`. All objects of such a set have to be finished ones.

## What comes out

`public/assets/characters/<id>.glb`: skinned `<Id>_plate`, `<Id>_mail`, ..., cloth grids, weapons as children of their sockets, empties. Materials `<id>_<set>`, plus `<id>_<set>_soft` for non-metals and `<id>_<set>_glow_*` for lamps
(they share the textures). Base colour, normal and ORM (occlusion, roughness, metalness) are WebP. `extras.chrome` (strength of the painted reflection in the retro look) is 1 for metal, .3 for mail.
`extras.detail` (strength of the shader's shared scratches) is .15 for metal and 0 for mail: compared in the engine at 0, .15, .55 and .6, from .5 on they lie over the plates like crumpled foil and hide patina and engraving.
Lamps get emission strength 3: 2 keeps the colour, 8 is white-hot. `public/assets/retro/<material>.png` belongs to the retro look. The summary lists triangles and texture sizes and complains about: too many triangles or too large textures for `knight` and `oswald`, missing contract nodes, cloth whose UVs are not exactly 0..1 or that has no `cols`, `rows`.

## Building blocks for your own pipeline

Knight and Oswald bake a dense sculpt to a light mesh with their own `finish.py` and take these parts from here:

* `materials.build(name, {'ao': image})` on any mesh with the attributes below, `materials.steady()` and `bake.gpu()` before the first bake.
* `packer.pack(tris, island, margin_px, res)` packs triangles by island number: returns rotation, offset and scale. `packer.pack_mesh(me, 'Atlas', margin_px=6, res=2048)` packs a Blender mesh in place. Results are cached.
* `detail.png(path, array)` writes PNGs, `detail.blur`, `detail.mail_textures(folder, 1024)` the ring mail tile (`detail.MAIL_TILE` metres wide).
* `bake.dilate(image, mask)` fills everything between the islands, `bake.drips(P, on, rivets)` paints what the rain washed down from the rivets.

## Good to know

* **Slow first run.** Cycles compiles Metal kernels for every new combination of shader features (many minutes on this busy machine), then they are cached. `materials.steady()` keeps the combination constant and `bake.gpu()` switches
  the background specialisation off. If you bake or render on your own: call both first.
* Look at a material inside Blender: `materials.build('steel')`, or `materials.build(name, {'ao': image})` with occlusion baked on UV layer `Atlas` (R 9 cm, G 1.4 cm, B drips).
* The outputs before lighting are emission nodes `BAKE_color`, `BAKE_orm` (R alpha, G roughness, B metal), `BAKE_emit`. Normals: bake NORMAL with `BSDF` linked to `OUT`.
* Plates need `edge`, `sides`, `strip` (written by `plate`), and `curv`, `seed`, `p1`, `p2` (written by `bake.fill_attributes`).
