/**
 * Somebody lives in the cells. A pair of round eyes opens in the dark behind the bars, follows the knight, blinks, and is gone when he comes close or when the mace strikes the floor.
 * Never more than two pairs, small and green: red is danger, blue the player, gold the boss, this is nobody's signal.
 */
import * as THREE from 'three/webgpu';
import type { Strip } from '../core/assets';
import { hyp } from '../core/util';
import { V, type Kit } from './kit';
import type { Sprite } from './sprites';

/** a dark place: x, height of the eyes, z. And the grille before it: in which plane (0 = x, 2 = z), where, open from and to, metres */
type Home = readonly [x: number, y: number, z: number, axis: 0 | 2, plane: number, from: number, to: number];
const HOMES: readonly Home[] = [
  [15.1, .95, -8.2, 0, 12.3, -9.0, -5.4], [15.8, 1.45, -6.4, 0, 12.3, -9.0, -5.4], [15.2, .9, 5.9, 0, 12.3, 4.9, 9.0], [15.9, 1.4, 8.4, 0, 12.3, 4.9, 9.0],
  [-15.2, .95, -1.6, 0, -12.3, -2.3, -.7], [-15.9, 1.45, 1.3, 0, -12.3, .3, 2.0], [6.4, .8, -16.2, 2, -14.4, 5.3, 7.6], [-6.2, .75, -15.7, 2, -14.4, -7.3, -5.3],
];
/** metres from the knight: closer they are shy, farther nobody would see them */
const SHY = 5.5, FAR = 17;
/** height of the picture, metres. It is twice as wide, the eyes fill half of that */
const SIZE = .68;
/** the lids need this long for half their way, seconds */
const LID = .075;
const HALF = 0, AHEAD = 1, LEFT = 2, RIGHT = 3;

interface Lurker { s: Sprite; /** nobody there = null */ at: Home | null; /** seconds until he comes or goes */ wait: number; /** what is left of a movement of the lids: down (3 to 2), shut (2 to 1), up (1 to 0) */ lid: number; leaves: boolean }

export class Lurkers {
  private readonly list: Lurker[]; private readonly sizes: Strip[]; private readonly p = V();
  constructor(private readonly kit: Kit, pairs = 2) {
    this.sizes = ['lurk8', 'lurk12', 'lurk16'].map(k => kit.s.strip[k]);
    this.list = Array.from({ length: pairs }, (_, i) => { const s = kit.s.hold('lurk12', SIZE); s.near = 0; s.fps = 1e-6; s.alpha = 0; s.layer = 0; return { s, at: null, wait: 2 + i * 5, lid: 0, leaves: false }; });
  }
  scare(): void { for (const o of this.list) { if (!o.at) o.wait = Math.max(o.wait, 3); else if (!o.leaves) this.leave(o); } }
  clear(): void { for (const o of this.list) if (o.at) this.leave(o); }
  private leave(o: Lurker): void { o.leaves = true; o.lid = LID * 3; }

  /** Where the look from the lens into a home passes its grille: the picture hangs there, so no bar lies over it and everything in the hall before it. How far that is from the home, 0..1; -1 = a wall is in the way */
  private through(h: Home, lens: ArrayLike<number>): number {
    const k = (h[4] - h[h[3]]) / (lens[12 + h[3]] - h[h[3]]);
    if (!(k > 0 && k < 1)) return -1;
    const p = this.p.set(h[0] + (lens[12] - h[0]) * k, h[1] + (lens[13] - h[1]) * k, h[2] + (lens[14] - h[2]) * k), side = h[3] ? p.x : p.z;
    return side > h[5] + .15 && side < h[6] - .15 ? k : -1;
  }

  /** the next home that the lens can look into, far enough from the knight and from the other pair */
  private come(o: Lurker, knight: THREE.Vector3, lens: ArrayLike<number>): void {
    const { r, ctx } = this.kit, first = r.int(HOMES.length), arena = ctx.world.arena;
    for (let k = 0; k < HOMES.length; k++) {
      const h = HOMES[(first + k) % HOMES.length], d = hyp(h[0] - knight.x, h[2] - knight.z), tx = h[0] - lens[12], tz = h[2] - lens[14];
      if (d < SHY + 1.5 || d > FAR || -(tx * lens[8] + tz * lens[10]) < hyp(tx, tz) * .75 || arena?.isCut?.(h[0], h[2]) || this.through(h, lens) < 0 || this.list.some(q => q.at === h)) continue;
      o.at = h; o.leaves = false; o.lid = LID * 2; o.wait = 5 + r.f() * 8;
      return;
    }
    o.wait = 1;
  }

  update(dt: number, knight: THREE.Vector3): void {
    const { kit } = this, { r } = kit, lens = kit.ctx.world.camera.matrixWorld.elements, arena = kit.ctx.world.arena;
    for (const o of this.list) {
      const q = o.s, h = o.at;
      o.wait -= dt;
      if (!h) { if (o.wait <= 0) this.come(o, knight, lens); continue; }
      const dx = knight.x - h[0], dz = knight.z - h[2], d = hyp(dx, dz), side = dx * lens[0] + dz * lens[2];
      if (!o.leaves && (o.wait <= 0 || d < SHY || d > FAR + 1)) this.leave(o);
      else if (o.lid <= 0 && r.f() < dt * .4) o.lid = LID * 3;
      o.lid = Math.max(0, o.lid - dt);
      const step = Math.ceil(o.lid / LID);
      if (o.leaves && step < 3 || arena?.isCut?.(h[0], h[2])) { o.at = null; o.wait = 3 + r.f() * 6; q.alpha = 0; continue; }
      const k = this.through(h, lens);
      q.alpha = k < 0 || step === 2 ? 0 : 1;
      q.x = this.p.x; q.y = this.p.y; q.z = this.p.z; q.size = SIZE * (1 - k);
      q.strip = kit.fitting(this.sizes, q.strip, this.p, q.size);
      q.from = step ? HALF : side > d * .25 ? RIGHT : side < d * -.25 ? LEFT : AHEAD;
    }
  }
}
