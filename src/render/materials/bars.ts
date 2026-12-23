/**
 * The bars of windows and cells are thinner than a pixel of the console from a few metres on. Rounded to whole pixels like the rest of the room, the two sides of such a bar
 * fall together in one place and not in the next, so pieces of it blink. Here every long bar that is too thin becomes a line of exactly one pixel, as one would draw it.
 *
 * Attribute `_out`: xyz = the way a corner has to go so that every face around it moves outwards by one unit, / 2 (at a sharp corner that is more than one unit),
 * w = half the thickness of the bar / `THICK`, negative for a bar that goes dark in the distance: every second one of a row, or a row far away is a grey board, and all before the sky. All zero: something that shares the shader and keeps its shape. So do most small parts: a thicker basket would hide its fire, a thicker chain has no links, a cage closes.
 */
import * as THREE from 'three/webgpu';
import { retroSize } from '../api';
import { Fn, attribute, cameraProjectionMatrix, modelViewMatrix, positionGeometry, select, smoothstep, step, varying, vec4 } from '../tsl';

const THICK = .064;
/** the bars of windows, cells and gate are straight and longer than this, bent iron has to be as large as the wheel in the vault, metres */
const LONG = 1.3, STRAIGHT = .15, WHEEL = 2.5;
/** what hangs higher than this stands before the sky, not before a dark cell. Thicker bars are posts, metres */
const SILL = 1.5, POST = .015;
/** meshes may share their corners (a side of the room that was split in two), so what was found is kept with the positions */
const known = new WeakMap<THREE.BufferAttribute | THREE.InterleavedBufferAttribute, THREE.BufferAttribute>();

export function layBars(mesh: THREE.Mesh, thin: boolean): void {
  const g = mesh.geometry, pos = g.attributes.position, idx = g.index;
  if (g.attributes._out) return;
  const n = pos.count, out = known.get(pos) ?? new THREE.Int8BufferAttribute(new Int8Array(n * 4), 4, true), data = out.array as Int8Array;
  known.set(pos, out);
  g.setAttribute('_out', out);
  if (!thin || !idx) return;

  // the same place is the same corner, whatever its normals say. A grid of a fifth of a millimetre, the room lies within 20 m
  const I = idx.array, corner = new Int32Array(n).fill(-1), P: number[] = [], seen = new Map<number, number>(), grid = (v: number): number => Math.round((v + 20) * 5000);
  for (let k = 0; k < I.length; k++) {
    const i = I[k], x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i), key = (grid(x) * 200000 + grid(y)) * 200000 + grid(z);
    let q = seen.get(key);
    if (q === undefined) { seen.set(key, q = P.length / 3); P.push(x, y, z); }
    corner[i] = q;
  }

  // corners that share a triangle belong to the same bar
  const m = P.length / 3, up = new Int32Array(m);
  for (let i = 0; i < m; i++) up[i] = i;
  const bar = (i: number): number => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
  for (let k = 0; k < I.length; k += 3) { const p = bar(corner[I[k]]); up[bar(corner[I[k + 1]])] = p; up[bar(corner[I[k + 2]])] = p; }

  // per bar its surface and its volume, per corner the mean of the faces around it
  const V = (): THREE.Vector3 => new THREE.Vector3(), a = V(), b = V(), c = V(), ab = V(), bc = V(), ca = V(), face = V(), mean = V();
  const faces = new Float32Array(I.length), sum = new Float32Array(m * 3), surface = new Float64Array(m), volume = new Float64Array(m);
  const add = (q: number, angle: number): void => { sum[q * 3] += face.x * angle; sum[q * 3 + 1] += face.y * angle; sum[q * 3 + 2] += face.z * angle; };
  for (let k = 0; k < I.length; k += 3) {
    const i = corner[I[k]], j = corner[I[k + 1]], l = corner[I[k + 2]], p = bar(i);
    ab.subVectors(b.fromArray(P, j * 3), a.fromArray(P, i * 3)); bc.subVectors(c.fromArray(P, l * 3), b); ca.subVectors(a, c);
    const twice = face.crossVectors(ab, bc).length();
    if (twice < 1e-10) continue;
    face.divideScalar(twice).toArray(faces, k);
    surface[p] += twice / 2;
    volume[p] += a.sub(b.fromArray(P, p * 3)).dot(face) * twice / 6; // seen from a corner of the same bar, so that no large numbers cancel out
    add(i, Math.PI - ab.angleTo(ca)); add(j, Math.PI - bc.angleTo(ab)); add(l, Math.PI - ca.angleTo(bc));
  }

  // which bars count, and half their thickness
  const box = new Map<number, THREE.Box3>(), thick = new Map<number, number>();
  for (let q = 0; q < m; q++) { const p = bar(q); let e = box.get(p); if (!e) box.set(p, e = new THREE.Box3()); e.expandByPoint(face.fromArray(P, q * 3)); }
  for (const [p, e] of box) {
    const [, w, l] = e.getSize(mean).toArray().sort((x, y) => x - y), half = 2 * Math.abs(volume[p]) / Math.max(surface[p], 1e-9); // exact for a long round or square one
    if (half > .003 && Math.hypot(w, l) > (w < STRAIGHT ? LONG : WHEEL)) thick.set(p, half); // a sheet has no volume
  }
  const rows = [...thick.keys()].filter(p => { const e = box.get(p)!; return thick.get(p)! < POST && e.max.y - e.min.y > 8 * Math.max(e.max.x - e.min.x, e.max.z - e.min.z); });
  const along = (p: number): number => { const e = box.get(p)!; return e.min.x + e.min.z; }; // the walls run along x or along z
  rows.sort((p, q) => along(p) - along(q)).forEach((p, i) => { if (i % 2 || box.get(p)!.min.y > SILL) thick.set(p, -thick.get(p)!); });

  // how far a corner has to go: the sharper it is, the farther
  const least = new Float32Array(m).fill(1);
  for (let q = 0; q < m; q++) mean.fromArray(sum, q * 3).normalize().toArray(sum, q * 3);
  for (let k = 0; k < I.length; k++) { const q = corner[I[k]], f = k - k % 3; least[q] = Math.min(least[q], mean.fromArray(sum, q * 3).dot(face.fromArray(faces, f))); }
  for (let k = 0; k < I.length; k++) {
    const i = I[k], q = corner[i], half = thick.get(bar(q)), far = 127 * .5 / Math.max(.5, least[q]);
    if (!half) continue;
    for (let d = 0; d < 3; d++) data[i * 4 + d] = Math.round(sum[q * 3 + d] * far);
    data[i * 4 + 3] = Math.round(127 * Math.max(-1, Math.min(1, half / THICK)));
  }
}

const out: any = attribute('_out', 'vec4'), at: any = modelViewMatrix.mul(vec4(positionGeometry, 1)), half: any = out.w.abs().mul(THICK), size: any = retroSize;
/** how much of one pixel the bar really fills */
const share: any = select(half.greaterThan(0), half.div(at.z.negate().div(cameraProjectionMatrix.element(1).y.abs().mul(size.y)).max(1e-4)), 1);
/** 0..1, how much light the bar carries from here */
export const barLight: any = varying(select(out.w.lessThan(0), smoothstep(.4, .9, share), 1), 'v_barLight');
/** Clip-space position in whole pixels of the console. A bar thinner than a pixel is drawn as a line: its axis chooses the pixel, its sides are the edges of that pixel */
export const barClip: any = Fn(() => {
  const p: any = cameraProjectionMatrix.mul(at).toVar(), axis: any = cameraProjectionMatrix.mul(vec4(at.xyz.sub(modelViewMatrix.mul(vec4(out.xyz.mul(2), 0)).xyz.mul(half)), 1)).toVar(), grid: any = size.mul(.5);
  const side: any = p.xy.div(p.w).mul(grid).toVar(), mid: any = axis.xy.div(axis.w).mul(grid).toVar();
  return p.w.greaterThan(.05).select(vec4(select(share.lessThan(1), mid.floor().add(step(mid, side)), side.round()).div(grid).mul(p.w), p.zw), p);
})();
