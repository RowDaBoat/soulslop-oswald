/**
 * Every stone of the room is a loose piece of its mesh. This finds the pieces and writes down for every corner where on its stone it lies, so that the
 * retro look can paint each stone like a little picture of its own: whole texels, a light upper edge, a dark lower one.
 *
 * Attribute `_piece`, four small numbers: x, y = texels from the left and from the lower edge / 256, z = (texels wide + 128 x texels high) / 32767,
 * w = a random number of the stone, 0..1. Negative w: a moulding or a drum, only its two ends are edges. All zero: no piece (no texture space).
 */
import * as THREE from 'three/webgpu';

type Attr = THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
/** meshes may share their corners (a side of the room that was split in two), so what was found is kept with the positions */
const known = new WeakMap<Attr, THREE.BufferAttribute>();

/** `grain` = texels per metre */
export function layPieces(mesh: THREE.Mesh, grain: number): void {
  const g = mesh.geometry, pos = g.attributes.position, uv = g.attributes.uv, idx = g.index;
  if (g.attributes._piece || !uv || !idx) return;
  const n = pos.count, out = known.get(pos) ?? new THREE.Int16BufferAttribute(new Int16Array(n * 4), 4, true), data = out.array as Int16Array;
  known.set(pos, out);
  g.setAttribute('_piece', out);

  // corners that share a triangle belong together
  const up = new Int32Array(n), I = idx.array;
  for (let i = 0; i < n; i++) up[i] = i;
  const top = (i: number): number => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
  for (let k = 0; k < I.length; k += 3) { const a = top(I[k]); up[top(I[k + 1])] = a; up[top(I[k + 2])] = a; }
  const id = new Int32Array(n).fill(-1), piece = new Int32Array(n), size: number[] = [];
  for (let i = 0; i < n; i++) { const t = top(i); if (id[t] < 0) { id[t] = size.length; size.push(0); } size[piece[i] = id[t]]++; }
  const count = size.length, first = new Int32Array(count + 1), list = new Int32Array(n), fill = new Int32Array(count);
  for (let p = 0; p < count; p++) first[p + 1] = first[p] + size[p];
  for (let i = 0; i < n; i++) list[first[piece[i]] + fill[piece[i]]++] = i;

  // per piece: area in the room and in texture space, mean normal, and which way the two texture axes run through the room
  mesh.updateWorldMatrix(true, false);
  const v = new THREE.Vector3(), P = new Float32Array(n * 3), U = new Float32Array(n * 2), S = new Float64Array(count * 11);
  for (let i = 0; i < n; i++) { v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld).toArray(P, i * 3); U[i * 2] = uv.getX(i); U[i * 2 + 1] = uv.getY(i); }
  for (let k = 0; k < I.length; k += 3) {
    const a = I[k], b = I[k + 1], c = I[k + 2], o = piece[a] * 11;
    const x1 = P[b * 3] - P[a * 3], y1 = P[b * 3 + 1] - P[a * 3 + 1], z1 = P[b * 3 + 2] - P[a * 3 + 2], x2 = P[c * 3] - P[a * 3], y2 = P[c * 3 + 1] - P[a * 3 + 1], z2 = P[c * 3 + 2] - P[a * 3 + 2];
    const u1 = U[b * 2] - U[a * 2], v1 = U[b * 2 + 1] - U[a * 2 + 1], u2 = U[c * 2] - U[a * 2], v2 = U[c * 2 + 1] - U[a * 2 + 1];
    const nx = y1 * z2 - z1 * y2, ny = z1 * x2 - x1 * z2, nz = x1 * y2 - y1 * x2, d = u1 * v2 - v1 * u2, s = Math.sign(d);
    S[o] += Math.hypot(nx, ny, nz); S[o + 1] += Math.abs(d);
    S[o + 2] += nx; S[o + 3] += ny; S[o + 4] += nz;
    S[o + 5] += s * (x1 * v2 - x2 * v1); S[o + 6] += s * (y1 * v2 - y2 * v1); S[o + 7] += s * (z1 * v2 - z2 * v1);
    S[o + 8] += s * (x2 * u1 - x1 * u2); S[o + 9] += s * (y2 * u1 - y1 * u2); S[o + 10] += s * (z2 * u1 - z1 * u2);
  }

  const N = new THREE.Vector3(), A = new THREE.Vector3(), B = new THREE.Vector3(), Pu = new THREE.Vector3(), Pv = new THREE.Vector3(), box = [0, 0, 0, 0];
  for (let p = 0; p < count; p++) {
    const o = p * 11, metres = Math.sqrt(S[o] / S[o + 1]);
    if (!(S[o + 1] > 1e-7) || !isFinite(metres)) continue;
    N.set(S[o + 2], S[o + 3], S[o + 4]);
    const flat = N.length() / S[o] > .9, floor = Math.abs(N.normalize().y) > .75;
    Pu.set(S[o + 5], S[o + 6], S[o + 7]).normalize();
    Pv.set(S[o + 8], S[o + 9], S[o + 10]).normalize();
    /** extent along the texture axes turned by `t`, returns the area */
    const span = (t: number): number => {
      const c = Math.cos(t), s = Math.sin(t);
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (let q = first[p]; q < first[p + 1]; q++) {
        const i = list[q] * 2, x = U[i] * c + U[i + 1] * s, y = U[i + 1] * c - U[i] * s;
        if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
      }
      box[0] = x0; box[1] = y0; box[2] = x1 - x0; box[3] = y1 - y0;
      return box[2] * box[3];
    };
    let turn = 0;
    if (flat) {
      // blocks lie crooked in the texture. Upright in the room first, and only if that fits badly (the round pavement) the tightest box
      const w = floor ? 'z' : 'y';
      turn = Math.atan2(-Pu[w], Pv[w]);
      turn -= Math.round(turn / (Math.PI / 2)) * Math.PI / 2;
      let best = turn, least = span(turn) * .87;
      for (let t = -40; t <= 40; t += 10) { const a = span(t * Math.PI / 180); if (a < least) { least = a; best = t * Math.PI / 180; } }
      if (best !== turn) for (const d of [5, 2.5, 1.2]) for (const s of [-1, 1]) { const t = best + s * d * Math.PI / 180, a = span(t); if (a < least) { least = a; best = t; } }
      turn = best;
    }
    span(turn);
    const c = Math.cos(turn), s = Math.sin(turn);
    A.copy(Pu).multiplyScalar(c).addScaledVector(Pv, s);
    B.copy(Pv).multiplyScalar(c).addScaledVector(Pu, -s);
    // which edge is the upper one? On the floor the one towards the altar
    const w = floor ? 'z' : 'y', swap = flat && Math.abs(A[w]) > Math.abs(B[w]), Y = swap ? A : B, X = swap ? B : A;
    const flipY = Math.abs(Y[w]) > .25 ? Y[w] < 0 : Y.x + Y.z < 0, flipX = (flipY ? -1 : 1) * v.crossVectors(Y, N).dot(X) < 0;
    const wide = swap ? 1 : 0, nx = Math.min(127, Math.max(1, Math.round(box[2 + wide] * metres * grain))), ny = Math.min(255, Math.max(1, Math.round(box[3 - wide] * metres * grain)));
    const q0 = list[first[p]] * 3, h = Math.sin(P[q0] * 127.1 + P[q0 + 1] * 311.7 + P[q0 + 2] * 74.7) * 43758.5453, own = Math.round((h - Math.floor(h)) * 32000 + 300) * (flat ? 1 : -1);
    for (let q = first[p]; q < first[p + 1]; q++) {
      const i = list[q], a = (U[i * 2] * c + U[i * 2 + 1] * s - box[0]) / (box[2] || 1), b = (U[i * 2 + 1] * c - U[i * 2] * s - box[1]) / (box[3] || 1), x = swap ? b : a, y = swap ? a : b;
      data[i * 4] = Math.round((flipX ? 1 - x : x) * nx / 256 * 32767);
      data[i * 4 + 1] = Math.round((flipY ? 1 - y : y) * ny / 256 * 32767);
      data[i * 4 + 2] = nx + 128 * ny;
      data[i * 4 + 3] = own;
    }
  }
}
