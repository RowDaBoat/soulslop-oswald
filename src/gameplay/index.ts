/**
 * Puts the game together and runs it. Order of one displayed frame:
 *   input > commands > [ player.step, boss.step, bodies apart, player.pose, boss.pose, combat ] x 1..n > flow > camera > arena, vfx, audio, hud > render
 */
import * as THREE from 'three/webgpu';
import { EventBus, type GameEvents } from '../core/events';
import { CFG } from '../core/config';
import { Input } from '../core/input';
import { GameLoop } from '../core/loop';
import { Random } from '../core/math';
import { arrived, bytes, download, mark, release, unpacked } from '../core/net';
import type { Frame, StyleName, World } from '../core/types';
import { createRenderStack } from '../render';
import { loadArena } from '../arena';
import { loadCharacter } from '../characters';
import { createVfx } from '../vfx';
import { createAudio } from '../audio';
import { createHud } from '../ui';
import type { Game } from './context';
import { Player } from './player';
import { Boss } from './boss';
import { Combat } from './combat';
import { CameraRig } from './camera';
import { Flow } from './flow';
import { Feel } from './feel';
import { keepApart } from './bodies';

export interface Switches { dev: boolean; skip: boolean; manual: boolean; passive: boolean; bot: string | null; seed: number }

type FailureKind = GameEvents['failure']['kind'];
class Failure extends Error { constructor(readonly kind: FailureKind, detail: string) { super(detail); } }

/** What has to be built once its files are here, in the order in which the loading screen speaks of it, each with its share of the bar. Before them come the bytes, after them, from .7 on, the shaders. */
const PARTS = {
  knight: { label: 'Forging the armour', share: .02 }, oswald: { label: 'Gilding the black plate', share: .03 }, arena: { label: 'Laying the stones', share: .07 },
  vfx: { label: 'Waking Oswald', share: .07 }, sound: { label: 'Tuning the bells', share: .01 },
};
type Part = keyof typeof PARTS;
const ORDER = Object.keys(PARTS) as Part[], BYTES = .5;

/** Lets the browser draw what has changed. A page in the background gets no pictures and goes on loading all the same. */
const later = () => new Promise<void>(r => { requestAnimationFrame(() => setTimeout(r)); setTimeout(r, 120); });

/** The game as a program (desktop/) may play sound at once, main.cjs has allowed it. A browser wants a key or a click first */
const PROGRAM = location.protocol === 'game:';

/** Why there can be no picture, or null. Without this question three would quietly take WebGL 2, where nothing of this game works. */
async function noGpu(): Promise<string | null> {
  if (!navigator.gpu) return isSecureContext ? 'this browser has no WebGPU' : 'WebGPU needs a page with https';
  return await navigator.gpu.requestAdapter({ featureLevel: 'compatibility' }).catch(() => null) ? null : 'WebGPU finds no graphics card';
}

export async function startGame(el: HTMLElement): Promise<void> {
  const q = new URLSearchParams(location.search), flag = (k: string) => q.has(k) && q.get(k) !== '0';
  const sw: Switches = { dev: flag('dev'), skip: flag('skip'), manual: flag('manual'), passive: flag('passive'), bot: q.get('bot'), seed: Number(q.get('seed')) || (Date.now() & 0x7fffffff) };
  const shown: StyleName = q.get('style') === 'retro' ? 'retro' : 'souls', other: StyleName = shown === 'souls' ? 'retro' : 'souls';
  const w = { scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(CFG.camera.fov, innerWidth / innerHeight, .05, 200), events: new EventBus(), flow: 'loading', style: shown, paused: false, device: 'mouse' } as World;
  let g: Game | null = null, failed = false;

  // The hud comes first and is there until the end: it owns the loading screen and also says what went wrong. While the game does not run it lives from this small loop.
  w.hud = createHud(); w.hud.init(w);
  const still: Frame = { dt: 0, realDt: 0, time: 0, frame: 0 }, built = new Set<Part>(); let alone = false, last = 0, told = -1, since = 0;
  /** the last true number of the renderer while it compiles */
  const shaders: { progress: number; label?: string } = { progress: 0 };
  w.events.on('loading', e => { if (e.progress > told) { shaders.progress = told = e.progress; shaders.label = e.label; since = performance.now(); } });
  /** A part that is being built counts what the loaders have unpacked of it. The rest is waiting for the graphics driver, sometimes for seconds and without anything to count: the bar creeps on
   *  towards the next mark and never reaches it. One that stands still looks like a page that hangs. */
  const report = () => {
    const open = ORDER.find(p => !built.has(p)), [got, size] = bytes(), creep = 1 - Math.exp((since - performance.now()) / 2500); let progress: number, label: string | undefined;
    if (open) {
      progress = BYTES * (size ? got / size : 0) + PARTS[open].share * (.4 * (open === 'vfx' ? 0 : unpacked()) + .55 * creep); label = PARTS[open].label;
      for (const p of built) progress += PARTS[p].share;
    } else { progress = shaders.progress ? Math.min(shaders.progress + .02 * creep, .985) : 0; label = shaders.label; }
    if (progress > told) { told = progress; w.events.emit('loading', { progress, label, bytes: got < size ? [got, size] : undefined }); }
  };
  const done = (part: Part) => { built.add(part); mark(); since = performance.now(); };
  const beat = (now: number) => {
    if (!alone) return; still.realDt = last ? Math.min((now - last) / 1000, .1) : 1 / 60; last = now; still.frame++;
    if (!failed) report(); w.hud.update(still); requestAnimationFrame(beat);
  };
  const hudAlone = (on: boolean) => { if (on && !alone) { last = 0; requestAnimationFrame(beat); } alone = on; };
  hudAlone(true);

  /** The end of the road: the hud says why, the game does not listen to anything any more. */
  const fail = (kind: FailureKind, detail: string) => {
    if (failed) return; failed = true;
    if (g) { g.loop.paused = true; g.flow.close(); }
    input?.dispose(); void w.renderer?.setAnimationLoop(null); hudAlone(true);
    w.events.emit('failure', { kind, detail });
  };
  let input: Input | null = null;

  try {
    const why = await noGpu(); if (why) throw new Failure('nogpu', why);

    // Everything slow at once: the downloads, the graphics device, the sound device
    download(shown);
    w.render = createRenderStack(); w.vfx = createVfx(); w.audio = createAudio();
    const renderer = w.renderer = w.render.createRenderer?.() ?? new THREE.WebGPURenderer({ antialias: true });
    el.append(renderer.domElement);
    const device = renderer.init().then(async () => {
      if (!(renderer.backend as { isWebGPUBackend?: boolean }).isWebGPUBackend) throw new Failure('nogpu', 'WebGPU did not start');
      const say = renderer.onDeviceLost; renderer.onDeviceLost = info => { say.call(renderer, info); fail('lost', info.message); };
      renderer.frameAutoUpdate = false;                                 // this loop says when a frame begins, see view()
      await w.render.init(w); fit();
    });
    let ratio = 0; const fit = () => { ratio = devicePixelRatio; w.render.resize(innerWidth, innerHeight); };
    const keys = input = new Input(renderer.domElement); keys.realPads = !sw.manual; keys.onGesture = () => w.audio.unlock();
    const sound = w.audio.init(w).catch(e => console.error('[audio]', e)).then(() => { if (PROGRAM) w.audio.unlock(); done('sound'); });

    const [, drawings] = await Promise.all([device, arrived(/^retro\//)]); if (drawings.length) console.warn('Some surfaces of the retro look are missing, they are derived from the other one.');
    addEventListener('resize', fit);
    /** every part is built as soon as its own files are here */
    const build = async <T>(part: Part, files: RegExp, make: () => Promise<T>): Promise<T> => {
      const lost = await arrived(files); if (lost.length) throw new Failure('assets', `missing: ${lost.join(', ')}`);
      const t = await make().catch(e => { throw new Failure('assets', `${part}: ${e instanceof Error ? e.message : String(e)}`); }); done(part); return t;
    };
    const [knight, oswald, arena] = await Promise.all([
      build('knight', /^(characters|anims)\/knight/, () => loadCharacter('knight', w)),
      build('oswald', /^(characters|anims)\/oswald/, () => loadCharacter('oswald', w)),
      build('arena', /^env\//, () => loadArena(w)),
    ]);
    w.arena = arena; await later();

    const rng = new Random(sw.seed), game = g = { w, input: keys, rng, passive: sw.passive, manual: sw.manual } as Game;
    const loop = game.loop = new GameLoop(f => sim(f), f => view(f));
    // camera, fighters and rules know each other only through the Game, so the order of construction does not matter to them
    game.player = new Player(game, knight); game.boss = new Boss(game, oswald); w.player = game.player; w.boss = game.boss;
    game.combat = new Combat(game); w.combat = game.combat; game.cam = new CameraRig(game); w.camRig = game.cam; game.flow = new Flow(game); const feel = new Feel(game);
    await later();
    await build('vfx', /^vfx\//, () => w.vfx.init(w)); await sound; release(); await later();

    const sim = (f: Frame) => {
      f.blind = !mode.fx;
      game.player.step(f); game.boss.step(f); if (f.dt > 0) keepApart(game);
      game.player.pose(f); game.boss.pose(f); game.combat.update(f);
    };
    /** fx: effects, sound and hud take part. draw: the picture is really rendered */
    const mode = { fx: true, draw: true };
    const view = (f: Frame) => {
      game.flow.update(f); if (!w.paused) game.cam.update(f);
      feel.update(f);
      if (mode.fx) { w.arena.update(f); w.vfx.update(f); w.audio.update(f); w.hud.update(f); }
      if (mode.draw) { renderer.updateFrame(f.realDt); w.render.render(f); }
    };
    const advance = (realDt: number) => {
      keys.update(Math.min(realDt, .1)); if (w.paused) keys.look.x = keys.look.y = 0; else bot?.(realDt);
      game.flow.commands(); loop.advance(realDt); keys.clear();
    };
    let bot: ((dt: number) => void) | null = null;

    // the starting picture decides what gets compiled, so set it up first
    game.flow.show(shown);
    const { playerSpawn: p, bossSpawn: b } = arena.data; game.player.reset(p.x, p.z, p.yaw); game.boss.reset(b.x, b.z, b.yaw);
    game.cam.snap(0); game.player.pose(still); game.boss.pose(still); game.cam.update(still);
    await w.render.precompile(shown);
    /** The look that is not shown yet. A player does not wait for it: it is made while the title stands, and F1 waits if he is quicker. */
    const second = async () => {
      const parts = await Promise.allSettled([w.render.precompile(other), w.audio.prepare(other)]);
      for (const x of parts) if (x.status === 'rejected') console.error('[second look]', x.reason);
      game.flow.lookReady(other);
    };
    if (sw.dev || sw.manual) await second();
    w.events.emit('loading', { progress: .99, label: 'Ready' }); await later();

    if (sw.dev) {
      const dev = await import('./dev');
      dev.expose(game, { mode, advance, setBot: x => { bot = x; } }, sw);
    }
    if (failed) return;
    hudAlone(false); keys.swallow(); if (sw.skip) game.flow.fightNow(); else game.flow.title();
    w.events.emit('loading', { progress: 1, label: 'Ready' });

    let before = 0, frames = 0;
    const tick = (now: number) => {
      const dt = before ? (now - before) / 1000 : 1 / 60; before = now;
      if (sw.manual && frames > 3) return;                              // from here on only __game.step moves the world
      if (ratio !== devicePixelRatio) fit();                            // the window went to another screen or the page was zoomed: not every browser sends 'resize' then
      advance(sw.manual ? 0 : dt); if (++frames === 4) (window as unknown as { __ready: boolean }).__ready = true;
    };
    await renderer.setAnimationLoop(tick);
    if (!sw.dev && !sw.manual) void second();
  } catch (e) {
    const kind = e instanceof Failure ? e.kind : 'error'; if (kind !== 'nogpu') console.error(e);
    fail(kind, e instanceof Error ? e.message : String(e));
  }
}
