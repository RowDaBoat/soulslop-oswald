# Credits: dungeon

Everything third-party in `public/assets/env/` is CC0. The room itself (piers, vaults, floor, walls, ironwork, bays, altar, candles, straw, banners, chains, cages) is modelled by the scripts in `art/dungeon/`.

| asset | author | licence | URL |
|---|---|---|---|
| Rock 2: wall stones, own coursed web masonry of the vault | Rob Tuytel | CC0 1.0 | https://polyhaven.com/a/rock_2 |
| Rock Boulder Dry: piers, mouldings, dressed stone | Dimitrios Savva, Rico Cilliers | CC0 1.0 | https://polyhaven.com/a/rock_boulder_dry |
| Worn Mossy Plasterwall: floor slabs | Amal Kumar | CC0 1.0 | https://polyhaven.com/a/worn_mossy_plasterwall |
| Castle Wall Slates: masonry inside the cells | Rob Tuytel | CC0 1.0 | https://polyhaven.com/a/castle_wall_slates |
| Brown Mud Rocks 01: earth, mortar, rubble slope | Rob Tuytel | CC0 1.0 | https://polyhaven.com/a/brown_mud_rocks_01 |
| Rust Coarse 01: iron | Dimitrios Savva, Rico Cilliers | CC0 1.0 | https://polyhaven.com/a/rust_coarse_01 |
| Weathered Brown Planks: door, beams, bed, roots | Dimitrios Savva, Rico Cilliers | CC0 1.0 | https://polyhaven.com/a/weathered_brown_planks |
| Thatch Roof Angled: straw | Rob Tuytel, Dimitrios Savva | CC0 1.0 | https://polyhaven.com/a/thatch_roof_angled |
| Gothic Statue: figure over the altar | Benny Weimer | CC0 1.0 | https://polyhaven.com/a/gothic_statue |
| Lion Head: spout of the basin | Tina | CC0 1.0 | https://polyhaven.com/a/lion_head |
| Brass Candleholders (no. 3) | Tina | CC0 1.0 | https://polyhaven.com/a/brass_candleholders |
| Kite Shield | Ulan Cabanilla | CC0 1.0 | https://polyhaven.com/a/kite_shield |
| Antique Estoc | James Ray Cock, Ulan Cabanilla | CC0 1.0 | https://polyhaven.com/a/antique_estoc |
| Treasure Chest | Rico Cilliers | CC0 1.0 | https://polyhaven.com/a/treasure_chest |
| Wooden Barrels 01 (barrel and broken staves) | James Ray Cock | CC0 1.0 | https://polyhaven.com/a/wooden_barrels_01 |
| Wooden Bucket 01 | James Ray Cock | CC0 1.0 | https://polyhaven.com/a/wooden_bucket_01 |
| Wooden Crate 01 | James Ray Cock | CC0 1.0 | https://polyhaven.com/a/wooden_crate_01 |
| Wooden Stool 02 | Kuutti Siitonen | CC0 1.0 | https://polyhaven.com/a/wooden_stool_02 |
| Anatomical human skeleton: cut into bones, stand removed, rigged, posed, aged | mint.gg | CC0 1.0 | https://mint.gg/free-3d-models/download/anatomical-human-skeleton.glb |
| Anatomical human skull: stand removed, jaw separated, some cracked | mint.gg | CC0 1.0 | https://mint.gg/free-3d-models/download/anatomical-human-skull.glb |

All textures were regraded (`art/dungeon/materials.json`), scans were decimated and packed into two atlases. The wall of bones in the ossuary is a relief that `art/dungeon/ossuary.py` renders from the skull and the bones of this skeleton. `node art/dungeon/fetch.mjs` downloads the originals again.
