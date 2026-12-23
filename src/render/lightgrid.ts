/**
 * Torch light, seen from afar. What a torch sends further than a few metres changes slowly through the room, so it is summed up once on a coarse 3D grid.
 * A stone pixel then reads one texel for all far torches together and works out only the one or two near ones exactly: a third of the cost of a loop over all.
 */
import * as THREE from 'three/webgpu';
import type { ArenaData } from '../core/types';
import { float, ivec3, renderGroup, smoothstep, texture3D, uniform } from './tsl';

/** between these distances (metres) a torch fades from "exact" to "in the grid" */
const NEAR = 2.4, FAR = 4.2;
/** box around the room with the cells behind it, metres, and size of a cell */
const MIN = new THREE.Vector3(-15, -1.2, -20), SIZE = new THREE.Vector3(30, 14.4, 40), CELL = .6;
const NX = Math.round(SIZE.x / CELL), NY = Math.round(SIZE.y / CELL), NZ = Math.round(SIZE.z / CELL);
/** A flame is not a point: this (square metres) is added to the squared distance, so stone right next to it glows orange instead of burning out */
export const FLAME2 = .55;
/** torches that can be near one point at the same time */
export const NEAR_MAX = 4;

const smooth = (a: number, b: number, x: number): number => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

export class LightGrid {
  private readonly sums = new Uint16Array(NX * NY * NZ * 4);
  private readonly lists = new Uint8Array(NX * NY * NZ * 4);
  private readonly sumTex: THREE.Data3DTexture;
  private readonly listTex: THREE.Data3DTexture;
  private readonly sumNode: any;
  private readonly listNode: any;
  /** colour of the far light with the flicker of this moment, per unit in the grid */
  readonly color: any = uniform(new THREE.Vector3()).setGroup(renderGroup);

  constructor() {
    const s = this.sumTex = new THREE.Data3DTexture(this.sums, NX, NY, NZ);
    s.format = THREE.RGBAFormat;
    s.type = THREE.HalfFloatType;
    s.minFilter = s.magFilter = THREE.LinearFilter;
    const l = this.listTex = new THREE.Data3DTexture(this.lists, NX, NY, NZ);
    l.format = THREE.RGBAFormat;
    l.type = THREE.UnsignedByteType;
    l.minFilter = l.magFilter = THREE.NearestFilter;
    s.needsUpdate = l.needsUpdate = true;
    this.sumNode = texture3D(s);
    this.listNode = texture3D(l);
  }

  /** torches do not move, so this runs once */
  build(torches: ArenaData['torches']): void {
    const half = THREE.DataUtils.toHalfFloat, reach = FAR + CELL * Math.sqrt(3) / 2;
    for (let k = 0, o = 0; k < NZ; k++) for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++, o += 4) {
      const x = MIN.x + (i + .5) * CELL, y = MIN.y + (j + .5) * CELL, z = MIN.z + (k + .5) * CELL;
      let sx = 0, sy = 0, sz = 0, sum = 0, n = 0;
      for (let t = 0; t < torches.length; t++) {
        const T = torches[t], dx = T.pos[0] - x, dy = T.pos[1] - y, dz = T.pos[2] - z, d2 = dx * dx + dy * dy + dz * dz, q = d2 / (T.range * T.range);
        if (q >= 1) continue;
        const d = Math.sqrt(d2);
        if (d < reach && n < NEAR_MAX) this.lists[o + n++] = t + 1;
        const e = T.intensity * T.color[0] * (1 - q * q) ** 2 / (d2 + FLAME2) * smooth(NEAR, FAR, d);
        sx += e * dx / d; sy += e * dy / d; sz += e * dz / d; sum += e;
      }
      while (n < NEAR_MAX) this.lists[o + n++] = 0;
      this.sums[o] = half(sx); this.sums[o + 1] = half(sy); this.sums[o + 2] = half(sz); this.sums[o + 3] = half(sum);
    }
    this.sumTex.needsUpdate = this.listTex.needsUpdate = true;
  }

  /** all far torches at a world position: xyz = sum of light x direction, w = sum of light, without colour */
  far(p: any): any { return this.sumNode.sample(p.sub(MIN).div(SIZE)).level(0); }
  /** share of a torch at this distance that is in the grid */
  share(dist: any): any { return smoothstep(NEAR, FAR, dist); }
  /** numbers of the near torches + 1, as vec4, filled from the front, 0 = none */
  near(p: any): any {
    const c: any = ivec3(p.sub(MIN).div(CELL).floor()).clamp(ivec3(0), ivec3(NX - 1, NY - 1, NZ - 1));
    return this.listNode.load(c).mul(255).add(.5).floor();
  }
  /** light on a surface with normal `n` from a sum like `far()` returns. Exact for one lamp and for light from all sides */
  static onto(n: any, sumL: any, sumE: any): any {
    const a: any = n.dot(sumL).toVar();
    return a.add(a.mul(a).add(sumE.mul(sumE).sub(sumL.dot(sumL)).max(0).mul(float(.25))).sqrt()).mul(.5);
  }
}
