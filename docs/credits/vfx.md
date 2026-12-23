# Credits: visual effects

No third-party assets. Everything in `public/assets/vfx/` was made for this game and can be made again with the scripts in `dev/`:

| files | made by |
|---|---|
| `souls/fire_*.webp`, `souls/smoke_*.webp`, `souls/burst_magic_a.webp`: flipbooks of fire, smoke and golden light | our own fluid solver on the GPU, `dev/vfx.bake.ts`, started with `node dev/vfx.bake.mjs <name>` |
| `souls/noise.png`, `flow.png`, `cracks_a.webp`, `cracks_b.webp`, `runes.webp` | computed, `node dev/vfx.tex.mjs`. The runes are strokes of our own, no font was used |
| `retro/fx.png`, `fx.json`, `mist.png`: all pixel art of the retro look | drawn pixel by pixel by `node dev/vfx.pixels.mjs`, no image is read |

Code from outside: only add-ons that come with three.js (MIT): `ConvexGeometry`, `BufferGeometryUtils`, and `meshopt_simplifier` by Arseny Kapoulkine (MIT), which thins out the mace for its aura.
