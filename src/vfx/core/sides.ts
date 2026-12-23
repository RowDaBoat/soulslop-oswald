/**
 * The sides of the room, for the shaders. The lens may stand outside, and the side it looks through sinks into the dark (src/arena/cutaway.ts).
 * What hangs on such a side, or drifts away from it, goes out together with its wall.
 */
import * as THREE from 'three/webgpu';
import type { IArena } from '../../core/types';
import { dot, float, int, Loop, max, min, mix, N, smoothstep, step, uniformArray } from './tsl';

const SIDES = 8;
/** a particle belongs to a side if it is not further away from it than this (m) */
const NEAR = 1.7;
/** outward normal x, z, its distance from the middle of the room, and how dark that side is, 0..1. Without a room they are far away */
const sides = Array.from({ length: SIDES }, () => new THREE.Vector4(1, 0, 1e3, 0)), middle = sides.map(() => new THREE.Vector2());
const uSides: N = uniformArray(sides, 'vec4');

/** takes the edges of the room. Call once, when the arena is there */
export function findSides(arena: IArena | undefined): void {
  const hull = arena?.data?.cameraHull; if (!hull) return;
  for (let i = 0; i < SIDES; i++) {
    const a = hull[i % hull.length], b = hull[(i + 1) % hull.length], x = b[1] - a[1], z = a[0] - b[0], l = Math.hypot(x, z) * Math.sign(x * a[0] + z * a[1]);
    sides[i].set(x / l, z / l, (a[0] * x + a[1] * z) / l, 0); middle[i].set((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
  }
}
/** how dark they are in this picture */
export function readSides(arena: IArena | undefined): void { if (arena) for (let i = 0; i < SIDES; i++) sides[i].w = arena.darkAt(middle[i].x, middle[i].y); }

const each = (body: (s: N) => void): void => { Loop({ start: int(0), end: int(SIDES), type: 'int', condition: '<' }, ({ i }: N) => body(uSides.element(i).toVar())); };
/** 0..1: how dark the side is that this place hangs on */
export const darkNear = (p: N): N => { const d = float(0).toVar(); each(s => d.assign(max(d, s.w.mul(step(s.z.sub(NEAR), dot(p.xz, s.xy)))))); return d; };
/** 1 in the room, falls to 0 over the last metres before its edge: `soft` metres where there is a wall, `open` metres where the wall is missing */
export const insideRoom = (p: N, soft: number, open: number): N => { const d = float(1).toVar(); each(s => d.assign(min(d, smoothstep(0, mix(float(soft), float(open), s.w), s.z.sub(dot(p.xz, s.xy)))))); return d; };
