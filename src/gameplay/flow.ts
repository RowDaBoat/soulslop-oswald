/**
 * The way through an evening with Oswald:
 *   loading > title > intro > fight > victory | defeat > retry_prompt > intro > fight ...
 * Also owns the pause, the mouse capture and the style swap, which work in every state.
 */
import * as THREE from 'three/webgpu';
import { clamp, lerp, ramp, smooth, smoother } from '../core/math';
import { ENDING } from '../core/config.ending';
import type { FlowState, Frame, StyleName } from '../core/types';
import type { Game } from './context';
import type { Shot } from './camera';

const WALK = 1.75;
/** the long entrance is only skipped by a second press within so many seconds after the first */
const ASK = 3;
/** seconds until a pause can be closed with the key that opened it, and until the title listens: a press that was meant for the loading screen shall do nothing */
const GUARD = .3, DEAF = .5;

const PAUSABLE: FlowState[] = ['intro', 'fight', 'victory', 'defeat', 'retry_prompt'];
const v1 = new THREE.Vector3(), v2 = new THREE.Vector3();
/** W is held, Ctrl lies next to Shift: one slip of the finger closes the tab in the middle of a fight. So the browser asks first */
const stay = (e: Event) => e.preventDefault();

export class Flow {
  /** seconds of wall time in the current state, pauses not counted */
  t = 0;
  /** how many battles were set up in this session */
  battles = 0;
  private long = true;                                                  // the first entrance is told in full
  private gateOpen = false; private risen = false; private cut = -1; private riseTime = 3;
  private swapping = false; private readonly looks = new Set<StyleName>(); private wish: StyleName | null = null;
  /** the title or the prompt was answered, maybe a moment before it was ready for that */
  private pressed = false;
  /** the first press in the long entrance, and how long the pause has lasted */
  private asked = -ASK; private held = 0;

  constructor(private g: Game) {
    const { w, input } = g;
    input.onGesture = d => { w.audio?.unlock(); if (d === 'mouse' && !w.paused && PAUSABLE.includes(w.flow)) this.capture(); };
    input.onLockLost = input.onFocusLost = () => { if (!g.manual) this.pause(true); };
    input.onDevice = d => { w.device = d; w.events.emit('device', { device: d }); };
    w.events.on('ui:command', e => { if (e.cmd === 'retry') { this.pause(false); if (w.flow !== 'loading' && w.flow !== 'title') this.begin(); } else this.pause(false); });
    w.events.on('boss:death', () => { if (w.flow === 'fight') { g.loop.slowMotion(.22, 1.7, .9); this.go('victory'); } });
    w.events.on('player:death', () => { if (w.flow === 'fight') { g.loop.slowMotion(.4, 1.3, .6); this.go('defeat'); g.cam.lockOn(null); } });
    w.events.on('hit', h => {
      const n = h.damage / 100;
      if (h.target === 'boss') input.rumble(h.kind === 'heavy' ? .55 : .25, .4, h.kind === 'heavy' ? 150 : 80);
      else if (h.outcome === 'parried') input.rumble(.3, 1, 170); else input.rumble(.45 + n * .35, .6, h.outcome === 'blocked' ? 130 : 280);
    });
    w.events.on('boss:impact', e => input.rumble(e.kind === 'mace_slam' ? .7 : .4, .2, 160));
  }
  private capture() { if (!this.g.manual) this.g.input.lock(); }

  private go(state: FlowState) {
    const w = this.g.w, prev = w.flow; if (prev === state) return;
    w.flow = state; this.t = 0; this.asked = -ASK; this.pressed = false; this.guard(); w.events.emit('flow', { state, prev });
  }
  private guard() { const { w, manual } = this.g; if (w.flow === 'fight' && !w.paused && !manual) addEventListener('beforeunload', stay); else removeEventListener('beforeunload', stay); }
  /** nothing goes on from here, see fail() in index.ts */
  close() { removeEventListener('beforeunload', stay); }

  /* --------------------------------------------------------- things that always work */

  /** F1, T or Start. Flips switches, both looks are ready. Only somebody who is quicker than the compiler during the first seconds of the title waits, then the swap follows by itself */
  setStyle(s: StyleName) {
    if (this.g.w.style === s || this.wish) return;
    if (this.looks.has(s)) this.show(s); else { this.wish = s; this.g.w.events.emit('style:wait', { style: s }); }
  }
  /** from now on this look can be shown without a hitch */
  lookReady(s: StyleName) { this.looks.add(s); if (this.wish === s) { this.wish = null; this.show(s); } }
  /** all parts take this look, whether it is ready or not: for the start */
  show(s: StyleName) {
    const { w } = this.g; if (this.swapping) return;
    this.swapping = true; w.style = s; this.looks.add(s);
    for (const o of [w.render, w.arena, w.player?.character, w.boss?.character, w.vfx, w.audio, w.hud]) try { o?.setStyle(s); } catch (e) { console.error('[style]', e); }
    w.events.emit('style', { style: s }); this.swapping = false;
  }

  pause(on: boolean) {
    const { w, loop, input } = this.g; if (on === w.paused || (on && !PAUSABLE.includes(w.flow))) return;
    w.paused = loop.paused = on; this.held = 0; this.guard();
    if (on) input.unlock(); else { input.swallow(); if (input.device === 'mouse') this.capture(); }
    w.events.emit('pause', { on });
  }

  /** hands this frame's commands to whoever they are for */
  commands() {
    const { w, input, cam, player } = this.g;
    for (const e of input.commands) {
      if (e.c === 'style') { this.setStyle(w.style === 'souls' ? 'retro' : 'souls'); continue; }
      if (w.paused) { if (e.c === 'confirm' || (e.c === 'pause' && this.held > GUARD)) { this.pause(false); return; } continue; }
      if (e.c === 'pause') { if (PAUSABLE.includes(w.flow)) { this.pause(true); return; } continue; }
      switch (w.flow) {
        case 'title': if (e.c === 'any' && this.t > DEAF) this.pressed = true; break;
        case 'intro':
          if (e.c !== 'any' || this.t < .35) break;
          // the long one is worth seeing: a stray press only asks. Two buttons in the same picture are one press
          if (this.long && this.t - this.asked > ASK) { this.asked = this.t; w.events.emit('skip:ask', { seconds: ASK }); break; }
          if (this.long && this.t === this.asked) break;
          this.skipIntro(); input.swallow(); return;
        case 'fight': case 'victory': case 'retry_prompt':              // the victor keeps his body and may walk about as long as he likes
          if (e.c === 'retry') this.pressed = w.flow === 'retry_prompt'; else if (!player.alive) break;
          else if (e.c === 'lock') cam.toggleLock(); else if (e.c === 'switch') cam.switchTarget(e.x, e.y); else player.command(e.c);
          break;
      }
    }
    if (this.pressed && !w.paused && (w.flow === 'title' || this.t > .5)) { if (input.device === 'mouse') this.capture(); input.swallow(); this.begin(); }
  }

  /* ------------------------------------------------------------------- states */

  /** everything is loaded */
  title() {
    this.setup(); this.g.player.state = 'enter'; this.go('title');         // 'enter': he waits behind the gate, and the walls of the room do not pull him in
    const { camera, arena } = this.g.w, b = arena.data.bossSpawn;
    // Oswald kneels in the middle of the picture, all of him below the letters of his name: however the camera breathes, the points of his crown stay at the same height of the screen
    this.g.cam.playShot((t, o) => {
      // a narrow window needs more distance: he and his mace stand between two lists of keys
      const a = b.yaw + .1 + Math.sin(t * .11) * .22, d = (8.4 + Math.sin(t * .07) * .4) * Math.max(1, 1.5 / camera.aspect), y = .72 + Math.sin(t * .09) * .08; o.fov = 42; o.roll = 0;
      o.pos.set(b.x + Math.sin(a) * d, y, b.z + Math.cos(a) * d);
      const up = Math.atan((CROWN.y - y) / d) - Math.atan((1 - 2 * CROWN.at) * Math.tan(o.fov * Math.PI / 360)); o.look.set(b.x, y + d * Math.tan(up), b.z);
    });
  }

  /** a clean table: positions, health, projectiles, camera. Called before every battle. */
  private setup() {
    const { w, player, boss, combat, loop } = this.g, A = w.arena.data;
    loop.reset(); combat.reset(); player.reset(A.playerSpawn.x, A.playerSpawn.z, A.playerSpawn.yaw); boss.reset(A.bossSpawn.x, A.bossSpawn.z, A.bossSpawn.yaw);
    player.controllable = false; this.g.cam.snap(A.playerSpawn.yaw); this.gateOpen = this.risen = false; this.cut = -1; this.battles++;
    w.events.emit('reset', {});
  }

  /** the entrance, long the first time, short afterwards */
  begin() {
    const { w, player, cam } = this.g, A = w.arena.data;
    if (w.flow === 'title') w.boss.gaze = 0; else this.setup();            // the title has laid the table already
    player.state = 'enter'; player.walkTo = { x: A.playerEntry.x, z: A.playerEntry.z, speed: WALK };
    if (!this.long) { const d = Math.min(2.4, A.playerEntry.z - A.playerSpawn.z); player.place(A.playerEntry.x, A.playerEntry.z - d, 0); if (cam.mode === 'cinematic') cam.endShot(0); cam.snap(0, .14); }
    this.gate(true); this.go('intro');
    if (this.long) cam.playShot(this.entrance);
  }

  /** straight into the fight, for ?skip=1 */
  fightNow() {
    const { w, player, boss, cam } = this.g, A = w.arena.data; if (w.flow === 'loading') this.go('title');
    this.setup(); player.place(A.playerEntry.x, A.playerEntry.z, 0); boss.wake(); if (cam.mode === 'cinematic') cam.endShot(0); cam.snap(0); this.go('intro'); this.long = false; this.fight();
  }

  private gate(open: boolean) { if (this.gateOpen !== open) { this.gateOpen = open; this.g.w.events.emit('gate', { open }); if (!open) this.g.cam.shake(.34); } }

  private riseNow(from = 0) { if (!this.risen) { this.risen = true; this.riseTime = this.g.boss.rise(from); } }

  private skipIntro() {
    const { w, player, boss, cam } = this.g, A = w.arena.data;
    if (this.long) player.place(A.playerEntry.x, A.playerEntry.z, 0);     // the short one runs through his own eyes, a jump would be seen
    this.gate(false); this.risen = true; boss.wake(); if (cam.mode === 'cinematic') { cam.snap(0, .14); cam.endShot(.8); }
    this.fight();
  }

  private fight() {
    const { player, boss, rng } = this.g; player.walkTo = null; if (player.state === 'enter') player.state = 'idle'; player.controllable = true;
    boss.pause(this.long ? rng.range(2.8, 3.4) : rng.range(1.2, 2));      // a moment to get one's bearings. A newcomer looks for the keys and reads how to lock on
    this.long = false; this.go('fight');
  }

  /* ---------------------------------------------------------- the entrance shots */

  /**
   * 1  low inside the hall, looking at the gate: the knight comes in and passes the camera
   * 2  over his shoulder: the hall, and far away something huge on its knees
   * 3  from below: Oswald rises
   * then the camera sweeps back behind the knight
   */
  private entrance = (t: number, o: Shot) => {
    const { w, player, boss } = this.g, A = w.arena.data, e = A.playerEntry, b = A.bossSpawn; o.roll = 0;
    if (t < SHOT2) {
      const k = t / SHOT2; o.pos.set(e.x + lerp(1.75, 1.5, k), lerp(.62, .8, k), e.z + lerp(1.3, .5, k)); player.chest(v1); o.look.copy(v1); o.look.y = lerp(1.45, 1.3, k); o.look.x += .25; o.fov = lerp(40, 46, k);
    } else if (t < SHOT3) {
      const k = smooth(ramp(t, SHOT2, SHOT3)); o.pos.set(e.x - lerp(1.15, .95, k), lerp(1.75, 1.95, k), player.pos.z - lerp(2.9, 2.3, k)); o.look.set(lerp(e.x + .3, b.x, .75), 1.75, b.z); o.fov = lerp(46, 40, k);
    } else {
      const k = smooth(ramp(t, SHOT3, SHOT3 + this.riseTime)); boss.character.worldPos('head', v1); const s = Math.sin(b.yaw), c = Math.cos(b.yaw);
      v2.set(b.x + s * lerp(5.5, 5.4, k) - c * lerp(1.9, 1.2, k), lerp(1.05, .7, k), b.z + c * lerp(5.5, 5.4, k) + s * lerp(1.9, 1.2, k));
      o.pos.copy(v2); o.look.set(lerp(b.x, v1.x, .6), lerp(1.65, Math.max(1.65, v1.y * .84), smoother(clamp(k * 1.4, 0, 1))), lerp(b.z, v1.z, .6)); o.fov = lerp(44, 52, k);
    }
  };

  /* ------------------------------------------------------------------ per frame */

  update(f: Frame) {
    const { w, player, boss, cam } = this.g; if (w.paused) { this.held += f.realDt; return; }
    this.t += f.realDt; const t = this.t;
    switch (w.flow) {
      case 'title': w.boss.gaze = smoother(ramp(t, 1.4, 3.8)); break;        // he has noticed somebody
      case 'intro':
        if (this.long) {
          if (t > SHOT2 + .75) this.gate(false);
          if (t > SHOT3 - .1) this.riseNow();
          if (this.risen && t > SHOT3 + this.riseTime + .35 && this.cut < 0) { this.cut = t; cam.snap(0, .14); cam.endShot(1.5); }
          if (this.cut > 0 && t > this.cut + 1.25) this.fight();
        } else {
          if (t > .55) this.gate(false);
          if (t > .15) this.riseNow(.4);
          if (t > 1.2 && (boss.state === 'pressure' || t > 3.2)) this.fight();
        }
        break;
      case 'victory': if (t > ENDING.victory.prompt) this.go('retry_prompt'); break;
      case 'defeat': if (t > ENDING.defeat.prompt) this.go('retry_prompt'); break;
    }
  }
}
const SHOT2 = 3.0, SHOT3 = 5.1;
/** the points of his crown while he kneels and looks up: height in metres as seen above his feet, and where they stand on the title screen (0 = upper edge). His name ends above that, see src/ui */
const CROWN = { y: 3.3, at: .35 };
