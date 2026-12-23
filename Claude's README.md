# Oswald, Gilded Dark Knight

One boss fight in a Gothic dungeon, in the browser. TypeScript, three.js `WebGPURenderer` and TSL, all characters, armour, weapons, clips and the room built in Blender for this game.
The same fight comes in two looks that can be swapped at any moment: a realistic dark-fantasy one, and a colourful, pixelated arcade one.

## Run it

Node 22 or newer, and a browser with WebGPU (Chrome or Edge 113 and later).

```bash
npm install
```

```bash
npm run dev
```

Then open http://localhost:5173 in Chrome or Edge. The first start in a browser compiles the shaders of both looks and takes some seconds longer than every later one.

Before you show it to somebody: open it once in the same browser, begin a fight and swap the look, so that everything is compiled. Use a visible window of its own, the game pauses when its page is hidden or loses the focus.
If anything goes wrong there are pictures and one minute of a fight in each look (without sound) in `docs/evidence/`.

`npm run build` writes a finished site to `dist/`; `npm run preview` serves it. It needs no server code, any static host will do.

## On GitHub Pages

`.github/workflows/pages.yml` builds the game and publishes `dist/` on every push to `main`, or by hand: Actions, "Publish to GitHub Pages", Run workflow. The address is https://rowdaboat.github.io/soulslop-oswald/
It has to be switched on once: Settings, Pages, Source "GitHub Actions". On a free GitHub plan that works only while the repository is public.
The fight tests are not part of it, they need a graphics card: run `npm test` before you push. A visit loads about 114 MB.

## Controls

| | mouse and keyboard | gamepad |
|---|---|---|
| Move | W A S D | left stick |
| Camera | mouse | right stick |
| Light attack | right button | R1 |
| Heavy attack | Shift + right button | R2 |
| Block | hold left button | L1 |
| Parry | Shift + left button | L2 |
| Lock on, let go | tap Shift | R3 |
| Next target | middle button | flick right stick |
| Potion | 1 | D-pad up |
| Change the look | F1 or T (F1 needs fn on most Mac keyboards) | Start |
| Pause and settings (volume, mouse speed, picture quality) | Esc | Select |

A blow you have started has to be finished. A block takes three quarters of the damage and stamina with it, a parry takes everything and breaks Oswald's sequence, a parry at the wrong moment takes a quarter.
Twenty-one hits bring him down. Eight bring you down, and five potions give back half of your life each.

## Look around in the project

| | |
|---|---|
| `src/gameplay` | rules, player, boss, camera, flow. Timing comes from the clips (`public/assets/anims/*.json`), numbers from `src/core/config.ts` |
| `src/characters` | skeletons, clip playback and blending, feet, cloth |
| `src/render` | both pictures: `souls` (baked light, shadows, ambient occlusion, reflections, volumetric beam, bloom, temporal anti-aliasing), `retro` (240 lines, vertex snap, dithering, sphere-map chrome) |
| `src/arena`, `src/vfx`, `src/audio`, `src/ui` | room, effects, sound and interface, each for both looks |
| `art/` | the Blender and Python sources of every asset, one command each (see below) |
| `docs/` | the brief, the production contract, the acceptance checklist with its pictures, credits |
| `tools/`, `dev/` | tests, cameras for screenshots and film strips, viewers |

Switches in the address: `?quality=medium` or `low` for weaker machines, `?style=retro` to begin in the arcade look, `?dev=1` for the test interface `window.__game` (described at the top of `src/gameplay/dev.ts`), `?dev=1&bot=good` to watch a bot play.

## Tests

They drive the real game in Chrome while `npm run dev` is running.

```bash
npm test
```

`node tools/qa/accept.mjs` checks the rules of the brief one by one, `node tools/tests/run.mjs` the fight in detail, `node dev/characters.check.mjs` rigs and clips.
`node tools/qa/dist.mjs` builds the site and plays it from the root of a server and from a folder below it, `node tools/qa/pace.mjs --size 2560x1440` measures the frame rate and the hitch of a swap (on a quiet machine).
`node tools/qa/moments.mjs --out shots` photographs 46 moments of the fight in both looks, `node tools/qa/film.mjs --out films` makes film strips (`--mp4 1` also videos, needs ffmpeg).

## Build the assets again

Only needed to change them. Blender 5, Python 3 and ffmpeg.

| | |
|---|---|
| knight | `art/knight/make.sh OUT.glb`, then `art/knight/deliver.sh OUT.glb` |
| Oswald | `art/oswald/make.sh WORK_FOLDER`, look at the result with `art/oswald/portrait.mjs`, then the same command with `--only-put`. The sources are a little newer than the model in the game (finer beads, more room behind the crown) |
| weapons | `blender -b --factory-startup -P art/weapons/make.py -- sword` (or `shield`, `flask`, `mace`) |
| clips | `tools/anim/anim build knight` and `tools/anim/anim build oswald`, manual in `tools/anim/README.md` |
| dungeon | `python3 art/dungeon/build.py` |
| music and sound | `art/audio/build.sh FOLDER` |
| loading screen, `index.html` | `node src/ui/art/build-boot.mjs` |

## Credits

Two authors have to be named wherever the game is published:

- Music: **"Juggernaut"** and **"Fate and Fortune"** by **Scott Buckley**, released under CC-BY 4.0, www.scottbuckley.com.au. Shortened, rearranged into loops, equalised and mastered for this game.
- Voices: "11 male human pain/death sounds" and "15 monster grunt/pain/death sounds" by **Michel Baradari**, CC-BY 3.0, https://opengameart.org. Pitched, filtered and layered with other sounds.

Everything else from outside is in the public domain (CC0) or, for the fonts, under the SIL Open Font License. The complete list with authors, licences and addresses is in `docs/credits/`.

## As a program for friends

`release/` holds the finished files: `Oswald-Mac.zip` (Apple chips and Intel), `Oswald-Windows.exe`, `Oswald-Linux.tar.gz` and `How to start.txt`, which goes with them. They are made from
`dist/` by `desktop/` (Electron: the game brings its own browser):

    npm run build && cd desktop && npm install && npm run mac && npm run win && npm run linux

The Linux file is packed as tar.gz so that it stays executable on the way. `node tools/qa/desktop.mjs --app path/to/Oswald.app/Contents/MacOS/Oswald` plays the packed program from the title to a
retry. Only the Mac program on an Apple chip has been
played from the finished file.

Linux: two things have to be settled before the program begins, so they stand in the start script that `desktop/build/after-pack.cjs` writes, not in `main.cjs`. `--ozone-platform=x11`: the window side
of Electron chooses Wayland before `main.cjs` runs, and then no window appears. `NODEVICE_SELECT=1`: on a PC with two graphics cards Chromium draws the window with the first card in Vulkan's list and
WebGPU takes the fast one. Mesa's device-select layer moves the card of the desktop to the front, and the game fails with "Device Lost". `OSWALD_GPU=1` prints what was chosen. Nothing is signed with a paid certificate, so every system asks once.

After an ending Space or the cross of the pad begins again. The victor can walk about until then.
