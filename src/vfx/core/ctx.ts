/** What every effect needs: clocks, textures, light list, random numbers, and where the interesting parts of the two fighters are. */
import { hyp } from './util';
import * as THREE from 'three/webgpu';
import { uniform, uniformArray, N } from './tsl';
import type { GameEvents } from '../../core/events';
import type { Frame, World } from '../../core/types';
import { vfxLights } from '../../render/api';
import { rig as lamps } from '../../render/rig';

export const MAX_LIGHTS = 20;

const OWN = [vfxLights.sword, vfxLights.mace, vfxLights.flash, vfxLights.magic];
/** seconds after which nothing of a blow is left to see */
const LASTS = 8;
/** these change how things look for good, however long ago they were */
const FOR_GOOD = new Set<keyof GameEvents>(['boss:death', 'player:death', 'boss:rise', 'boss:phase']);
/** an event as it was: the vectors in it belong to gameplay and move on */
const keep = (e: any): any => { const o = { ...e }; for (const k in o) if (o[k]?.isVector3) o[k] = o[k].clone(); return o; };
export class Ctx {
  /** game time of the effects (stands still in hit-stop and pause) and wall time */
  readonly time: N = uniform(0); readonly wall: N = uniform(0);
  /** For the light on smoke: torches first, then the four moving effect lights. w = 1: a flash. Stone and steel show it, thin mist hardly takes any of it, or it would hang over the floor as a beige cloth */
  readonly lightPos = Array.from({ length: MAX_LIGHTS }, () => new THREE.Vector4(0, -99, 0, 1)); readonly lightCol = Array.from({ length: MAX_LIGHTS }, () => new THREE.Vector4());
  readonly uLightPos: N = uniformArray(this.lightPos, 'vec4'); readonly uLightCol: N = uniformArray(this.lightCol, 'vec4'); readonly uLights: N = uniform(0, 'int');
  /** the moonbeam: a point on its axis, direction towards the sky, radius and colour */
  readonly moonP: N = uniform(new THREE.Vector3()); readonly moonD: N = uniform(new THREE.Vector3(0, 1, 0)); readonly moonC: N = uniform(new THREE.Color(.55, .68, 1)); readonly moonR: N = uniform(1.7);
  readonly ambient: N = uniform(new THREE.Color(.05, .06, .085));
  /** metres from the lens to the player. Smoke in front of that thins out, so that nothing ever hides him */ readonly view: N = uniform(1.6);
  /** candela of the flash light that come from coals on the floor. They light stone and bodies, but not the dust that rolls over them: it would stand before Oswald as a golden cloth */ coals = 0;
  /** flames that stand on a burning body: the ending says where and how high (m, 0 = none), the fire of the room draws them */ readonly pyre = Array.from({ length: 34 }, () => ({ p: new THREE.Vector3(), h: 0 }));
  t = 0; w = 0;
  constructor(readonly world: World) { const m = world.arena?.data?.moon; if (m) { (this.moonP.value as THREE.Vector3).fromArray(m.target); (this.moonD.value as THREE.Vector3).fromArray(m.pos).sub(this.moonP.value).normalize(); (this.moonC.value as THREE.Color).setRGB(...m.color).multiplyScalar(m.intensity); } }
  /* Tests and bots run whole fights without a picture (`__game.sim`): events arrive, but nobody calls `update`. Without care every blow of that time would flash up at once in the next picture. So they are kept with
     their time, and `catchUp` lets the effects live through them quickly. In a normal game each frame is seen and none of this happens. */
  /** the frame object of the game loop: it goes on counting while nobody looks */ private clock: Frame | null = null; private seen = -1; private lastTime = 0; private missed: { t: number; good: boolean; go: () => void }[] = [];
  /** listen to the fight */
  on<K extends keyof GameEvents>(k: K, fn: (e: GameEvents[K]) => void): void {
    if (k === 'reset') { this.world.events.on(k, e => { this.missed.length = 0; fn(e); }); return; }
    this.world.events.on(k, e => {
      const c = this.clock, q = this.missed; if (!c || c.frame === this.seen) { fn(e); return; }
      while (q.length && !q[0].good && q[0].t < c.time - LASTS) q.shift();
      const p = e as any, id = p.id, now = keep(p), live = k === 'circlet:conjure' || k === 'circlet:shoot'; q.push({ t: c.time, good: FOR_GOOD.has(k), go: () => { if (!live) fn(now); else if (p.alive && p.id === id) fn(e); } }); });
  }
  /** call at the end of each update */
  saw(f: Frame) { this.clock = f; this.seen = f.frame; this.lastTime = f.time; }
  /** true when frames went by unseen */
  behind(f: Frame) { return this.seen >= 0 && f.frame > this.seen + 1; }
  /** the unseen time up to the start of this frame, in steps, with everything that happened in it */
  catchUp(f: Frame, step: (dt: number) => void) {
    const end = f.time - f.dt; let t = Math.max(this.lastTime, end - LASTS); const run = (to: number) => { while (to - t > 1e-4) { const dt = Math.min(1 / 30, to - t); step(dt); t += dt; } };
    const q = this.missed; this.missed = []; for (const m of q) { if (m.t < t - 1e-4 && !m.good) continue; run(Math.min(m.t, end)); m.go(); } run(end);
  }
  /** the lamps as they are lit right now */
  update() {
    const p = this.world.player?.character?.root.position, c = this.world.camera.position; this.view.value = p && this.world.flow !== 'loading' ? Math.min(7, Math.max(1.6, hyp(p.x - c.x, p.y + 1 - c.y, p.z - c.z))) : 1.6;
    const T = this.world.arena?.data?.torches ?? []; let n = 0; for (let i = 0; i < T.length && n < MAX_LIGHTS - 4; i++) { const t = T[i], k = t.intensity * (lamps.flicker[t.group & 7] ?? 1); this.lightPos[n].set(t.pos[0], t.pos[1], t.pos[2], t.range); this.lightCol[n++].set(t.color[0] * k, t.color[1] * k, t.color[2] * k, 0); }
    for (const l of OWN) { const flash = l === vfxLights.flash, I = l.intensity - (flash ? this.coals : 0); if (I < .05) continue; this.lightPos[n].set(l.position.x, l.position.y, l.position.z, l.distance || 10); this.lightCol[n++].set(l.color.r * I, l.color.g * I, l.color.b * I, flash ? 1 : 0); } this.uLights.value = n;
  }
}
