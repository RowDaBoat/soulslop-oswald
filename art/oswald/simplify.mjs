// The arithmetic of reduce.py: every piece in a ladder of coarser and coarser versions (meshoptimizer; vertices are never moved, only left out), and for each of them how far its surface has really moved.
//   node art/oswald/simplify.mjs FOLDER ERROR,ERROR,... (metres, rising) LINE
// FOLDER/pieces.json = [{name, v: [first, number] (vertices), t: [first, number] (triangles), a: number of attributes, ao: first attribute, w: [weight per attribute, metres per unit], lock}]
// p.f32 positions, n.f32 normals, a.f32 attributes (the first two: place on the chart, metres), g.i32 chart of every vertex, i.u32 triangles (counted from the first vertex of the piece), s.u8 seen (per triangle), k.i32 place on the border (vertices on the edge of a plate under a bead, else -1)
// w.i32 beads and collars as grids, see sweeps() in reduce.py; s: [first number, how many of them]. A bead may leave its course by 1 / LINE of what a surface may move
// writes ladder.json = per piece [[first index, number of indices, deviation in metres], ...] and ladder.u32. Triangles that nobody sees are left out
import { MeshoptSimplifier as S } from 'meshoptimizer'; import fs from 'node:fs'; import path from 'node:path';
const [dir, errors, line = '3'] = process.argv.slice(2), LINE = +line, rd = (f, T) => { const b = fs.readFileSync(path.join(dir, f)); return new T(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)); };
await S.ready; const L = JSON.parse(fs.readFileSync(path.join(dir, 'pieces.json'), 'utf8')), P = rd('p.f32', Float32Array), N = rd('n.f32', Float32Array), A = rd('a.f32', Float32Array), G = rd('g.i32', Int32Array), I = rd('i.u32', Uint32Array), Z = rd('s.u8', Uint8Array), K = rd('k.i32', Int32Array), GRID = rd('w.i32', Int32Array), E = errors.split(',').map(Number);
const clamp = x => x < 0 ? 0 : x > 1 ? 1 : x;
/** the triangles `r` on their charts. The result finds the one under a point (x, y on chart g; q = the place in space): .t (or -1), .d = from q to the surface, .out = the point lies beside every triangle */
function chart(r, pos, uv, grp) {
  const m = r.length / 3, T = new Float64Array(m * 7); let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (let t = 0; t < m; t++) { const a = r[t * 3], b = r[t * 3 + 1], c = r[t * 3 + 2], ax = uv(a, 0), ay = uv(a, 1), bx = uv(b, 0) - ax, by = uv(b, 1) - ay, cx = uv(c, 0) - ax, cy = uv(c, 1) - ay, det = bx * cy - by * cx; T.set([ax, ay, bx, by, cx, cy, Math.abs(det) < 1e-13 ? 0 : 1 / det], t * 7); }
  for (const i of r) { const x = uv(i, 0), y = uv(i, 1); if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  // a grid over the charts, so that a point only meets the triangles around it
  const cell = Math.max(Math.sqrt((x1 - x0) * (y1 - y0) / m) * 1.4, 4e-4), nx = Math.ceil((x1 - x0) / cell) + 3, grid = new Map(), at = x => Math.floor(x / cell) + 1, done = new Int32Array(m).fill(-1), every = [...Array(m).keys()]; let stamp = 0;
  for (let t = 0; t < m; t++) { const o = t * 7; if (!T[o + 6]) continue; const X = [T[o], T[o] + T[o + 2], T[o] + T[o + 4]], Y = [T[o + 1], T[o + 1] + T[o + 3], T[o + 1] + T[o + 5]], g = grp[r[t * 3]], a = at(Math.min(...X) - x0 - 1e-4), b = at(Math.max(...X) - x0 + 1e-4), c = at(Math.min(...Y) - y0 - 1e-4), d = at(Math.max(...Y) - y0 + 1e-4); for (let j = c; j <= d; j++) for (let i = a; i <= b; i++) { const k = (j * nx + i) * 4096 + g, l = grid.get(k); if (l) l.push(t); else grid.set(k, [t]); } }
  const off = (t, u, v, q, d) => { const w = 1 - u - v, a = r[t * 3] * 3, b = r[t * 3 + 1] * 3, c = r[t * 3 + 2] * 3; for (let k = 0; k < 3; k++) d[k] = pos[a + k] * w + pos[b + k] * u + pos[c + k] * v - q[k]; return Math.hypot(d[0], d[1], d[2]); };
  return (x, y, g, q) => {                                                                             // charts overlap a little where a bead turns a sharp corner: of all triangles under a point the nearest one in space counts
    const hit = { t: -1, d: [0, 0, 0], out: false }, d = [0, 0, 0]; let near = 1e9, best = 1e9, bt = -1, bu = 0, bv = 0; stamp++;
    const test = t => { if (done[t] === stamp) return; done[t] = stamp; const o = t * 7, k = T[o + 6]; if (!k || grp[r[t * 3]] !== g) return; const dx = x - T[o], dy = y - T[o + 1]; let u = (dx * T[o + 5] - dy * T[o + 4]) * k, v = (T[o + 2] * dy - T[o + 3] * dx) * k, e = 0;
      if (u < 0 || v < 0 || u + v > 1) {                                                                // the nearest place on one of its three edges
        const bx = T[o + 2], by = T[o + 3], cx = T[o + 4], cy = T[o + 5]; let h = clamp((dx * bx + dy * by) / (bx * bx + by * by + 1e-18)); e = Math.hypot(h * bx - dx, h * by - dy); u = h; v = 0;
        h = clamp((dx * cx + dy * cy) / (cx * cx + cy * cy + 1e-18)); let f = Math.hypot(h * cx - dx, h * cy - dy); if (f < e) { e = f; u = 0; v = h; }
        const gx = cx - bx, gy = cy - by; h = clamp(((dx - bx) * gx + (dy - by) * gy) / (gx * gx + gy * gy + 1e-18)); f = Math.hypot(bx + h * gx - dx, by + h * gy - dy); if (f < e) { e = f; u = 1 - h; v = h; } }
      if (e < 1e-4) { const l = off(t, u, v, q, d); if (l < near) { near = l; hit.t = t; hit.d = [...d]; } } else if (e < best) { best = e; bt = t; bu = u; bv = v; } };
    const i0 = at(x - x0), j0 = at(y - y0); let k = 0;
    for (; k < 7; k++) { for (let j = j0 - k; j <= j0 + k; j++) for (let i = i0 - k; i <= i0 + k; i += (j === j0 - k || j === j0 + k || !k) ? 1 : 2 * k) { if (i < 0 || j < 0 || i >= nx) continue; const l = grid.get((j * nx + i) * 4096 + g); if (l) for (const t of l) test(t); } if (hit.t >= 0 || best <= k * cell) break; }
    if (k === 7) every.forEach(test);
    if (hit.t < 0 && bt >= 0) { off(bt, bu, bv, q, d); hit.t = bt; hit.d = [...d]; hit.out = true; } return hit; };
}
/** thins out a line of n cross-sections with `lines` points each. at(l, i, k) = coordinate. (error) -> {stay: the ones that are left, off: how far each one is from what is left}: as few as possible, evenly spread */
function thinner(at, n, lines, most) {
  const far = (a, b, i) => { let w = 0; for (let l = 0; l < lines; l++) { let ux = at(l, b, 0) - at(l, a, 0), uy = at(l, b, 1) - at(l, a, 1), uz = at(l, b, 2) - at(l, a, 2), x = at(l, i, 0) - at(l, a, 0), y = at(l, i, 1) - at(l, a, 1), z = at(l, i, 2) - at(l, a, 2); const h = clamp((x * ux + y * uy + z * uz) / (ux * ux + uy * uy + uz * uz + 1e-18)); w = Math.max(w, Math.hypot(x - h * ux, y - h * uy, z - h * uz)); } return w; };
  const T = []; for (let a = 0; a < n - 1; a++) { const r = [0]; for (let b = a + 2; b < n; b++) { let w = 0; for (let i = a + 1; i < b; i++) w = Math.max(w, far(a, b, i)); r.push(w); if (w > most * 2.5) break; } T.push(r); }
  return e => { const cost = new Float64Array(n).fill(1e9), from = new Int32Array(n); cost[0] = 0; for (let a = 0; a < n - 1; a++) T[a].forEach((w, k) => { const c = cost[a] + 1 + .5 * (w / e) ** 2; if (w <= e && c < cost[a + 1 + k]) { cost[a + 1 + k] = c; from[a + 1 + k] = a; } });
    const stay = [n - 1]; while (stay[0]) stay.unshift(from[stay[0]]); const off = new Float64Array(n); for (let j = 1; j < stay.length; j++) for (let i = stay[j - 1] + 1; i < stay[j]; i++) off[i] = far(stay[j - 1], stay[j], i); return { stay, off }; };
}
/** one bead or collar: (error) -> its triangles, the places that are left, the deviations (those along the line times LINE) */
function sweep(g, R, C, closed, turned, place, pos, most, back) {
  const co = (r, c, k) => pos[g[r * C + c] * 3 + k]; let first = 0;
  if (closed) { let worst = 2; for (let c = 0; c < C; c++) { const [a, b] = [(c + C - 1) % C, (c + 1) % C], u = [0, 1, 2].map(k => co(0, c, k) - co(0, a, k)), v = [0, 1, 2].map(k => co(0, b, k) - co(0, c, k)), t = (u[0] * v[0] + u[1] * v[1] + u[2] * v[2]) / (Math.hypot(...u) * Math.hypot(...v) + 1e-18); if (t < worst) { worst = t; first = c; } } }     // a ring is cut open where it turns the most
  const n = C + (closed ? 1 : 0), col = i => (i + first) % C, along = thinner((r, i, k) => co(r, col(i), k), n, R, most / LINE), around = thinner((c, r, k) => co(r, c, k), R, C, most);
  return e => { const a = along(e / LINE), b = around(e), t = []; for (let j = 1; j < b.stay.length; j++) for (let i = 1; i < a.stay.length; i++) { const p = [[b.stay[j - 1], a.stay[i - 1]], [b.stay[j - 1], a.stay[i]], [b.stay[j], a.stay[i]], [b.stay[j], a.stay[i - 1]]].map(([r, c]) => g[r * C + col(c)]); if (turned) p.reverse(); const A = [p[0], p[1], p[2], p[0], p[2], p[3]], B = [p[1], p[2], p[3], p[1], p[3], p[0]]; t.push(...(back(A) > back(B) + 1e-9 ? B : A)); }     // where the bead turns a sharp corner it folds over itself: the diagonal that shows less of its back
    const D = []; for (let r = 0; r < R; r++) for (let i = 0; i < C; i++) D.push(Math.max(a.off[i] * LINE, b.off[r])); return { t, stay: a.stay.map(i => place[col(i)]), D }; };
}
const SPOTS = [[1 / 3, 1 / 3], [.08, .08], [.84, .08], [.08, .84], [.46, .46], [.08, .46], [.46, .08], [.25, .5], [.5, .25], [.25, .25]];
const chunks = [], ladder = []; let total = 0;
for (const p of L) {
  const [v0, nv] = p.v, [t0, nt] = p.t, pos = P.slice(v0 * 3, (v0 + nv) * 3), idx = I.slice(t0 * 3, (t0 + nt) * 3), at = A.slice(p.ao, p.ao + nv * p.a), grp = G.subarray(v0, v0 + nv), steps = [], uv = (i, k) => at[i * p.a + k];
  const put = (r, d) => { steps.push([total, r.length, d]); chunks.push(r); total += r.length; };
  const see = Z.subarray(t0, t0 + nt), seenAll = see.every(x => x), own = Uint32Array.from({ length: nt }, (_, i) => i).filter(i => see[i]), full = new Uint32Array(own.length * 3); own.forEach((t, k) => { for (let c = 0; c < 3; c++) full[k * 3 + c] = idx[t * 3 + c]; }); put(full, 0);
  if (p.lock || nt < 8 || !own.length) { ladder.push(steps); continue; }
  const turned = r => { let sum = 0; for (let t = 0; t < r.length; t += 3) { const [a, b, c] = [r[t] * 3, r[t + 1] * 3, r[t + 2] * 3], u = [0, 1, 2].map(k => pos[b + k] - pos[a + k]), v = [0, 1, 2].map(k => pos[c + k] - pos[a + k]), n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]], l = Math.hypot(...n), h = [0, 1, 2].map(k => N[v0 * 3 + a + k] + N[v0 * 3 + b + k] + N[v0 * 3 + c + k]);
    if (n[0] * h[0] + n[1] * h[1] + n[2] * h[2] < -.08 * l * Math.hypot(...h)) sum += l / 2; } return sum; };                                                                 // square metres that show their back: a hole in the picture
  const look = new Uint8Array(nv); for (const i of full) look[i] = 1; const pts = []; for (let i = 0; i < nv; i++) if (look[i]) pts.push(i);
  const scale = S.getScale(pos, 3), W = p.w.map(w => w / scale), fine = seenAll ? null : chart(idx, pos, uv, grp); let last = nt * 3;
  // beads first, then the plate, whose edge has to keep every place a bead has kept: otherwise the two run apart and the bead is thick here and thin there
  const own2 = K.subarray(v0, v0 + nv), part = new Uint8Array(nv), sw = []; for (let k = 0, o = p.s[0]; k < p.s[1]; k++) { const [R, C, closed, turned_] = GRID.subarray(o, o + 4), place = GRID.subarray(o + 4, o + 4 + C), g = GRID.subarray(o + 4 + C, o += 4 + C + R * C); for (const i of g) part[i] = 1; sw.push(sweep(g, R, C, closed, turned_, place, pos, E.at(-1), turned)); }
  const plain = pts.filter(i => !part[i]);
  const plates = r => sw.length ? r.filter((_, i) => { const t = i - i % 3; return !(part[r[t]] && part[r[t + 1]] && part[r[t + 2]]); }) : r, folded = turned(plates(full));
  const rest = plates(idx);
  const both = e => { const q = sw.map(f => f(e)), stay = new Set(q.flatMap(x => x.stay)), lock = sw.length ? Uint8Array.from(own2, k => k >= 0 && stay.has(k) ? 1 : 0) : null, t = q.flatMap(x => x.t); if (!rest.length) return [Uint32Array.from(t), q.flatMap(x => x.D)];
    const m = S.simplifyWithAttributes(rest, pos, 3, at, p.a, W, lock, 0, e, ['ErrorAbsolute'])[0], r = new Uint32Array(m.length + t.length); r.set(m); r.set(t, m.length); return [r, q.flatMap(x => x.D)]; };
  for (const e of E) {
    const [r, beads] = both(e); if (r.length > last * .985) continue; last = r.length; const m = r.length / 3; if (!m) break;
    const find = chart(r, pos, uv, grp), D = beads; for (const i of plain) {
      const f = find(uv(i, 0), uv(i, 1), grp[i], pos.subarray(i * 3, i * 3 + 3)); if (f.t < 0) { D.push(.004); continue; } const d = f.d, l = Math.hypot(...d), o = (v0 + i) * 3, h = d[0] * N[o] + d[1] * N[o + 1] + d[2] * N[o + 2];
      D.push(f.out ? l : Math.max(Math.abs(h), .4 * l)); }                                              // an outline counts in full, a texture that slides along the plate less than half
    D.sort((a, b) => a - b);                                                                         // a few points sit on a fold of the chart and are measured wrongly, so the worst one says little
    const q = x => D[Math.floor((D.length - 1) * x)], dev = .45 * q(.90) + .45 * q(.97) + .10 * q(1); let keep = r;
    if (!seenAll) {                                                                                   // a coarse triangle may only go when nothing of what it covers was ever seen: asked from both sides, because either of the two can be the smaller one
      const ok = new Uint8Array(m), mid = (x, w) => x[0] * w[0] + x[1] * w[1] + x[2] * w[2];
      const ask = (f, i, w) => f(mid(i.map(k => uv(k, 0)), w), mid(i.map(k => uv(k, 1)), w), grp[i[0]], [0, 1, 2].map(k => mid(i.map(j => pos[j * 3 + k]), w)));
      for (const t of own) { const h = ask(find, [idx[t * 3], idx[t * 3 + 1], idx[t * 3 + 2]], [1 / 3, 1 / 3, 1 / 3]); if (h.t >= 0) ok[h.t] = 1; }
      for (let t = 0; t < m; t++) for (const [u, v] of SPOTS) { if (ok[t]) break; const h = ask(fine, [r[t * 3], r[t * 3 + 1], r[t * 3 + 2]], [1 - u - v, u, v]); if (h.t < 0 || see[h.t]) ok[t] = 1; }
      keep = r.filter((_, i) => ok[i / 3 | 0]); }
    put(keep, dev + .6 * Math.sqrt(Math.max(turned(plates(keep)) - folded, 0)));
  }
  ladder.push(steps);
}
const out = new Uint32Array(total); let o = 0; for (const c of chunks) { out.set(c, o); o += c.length; } fs.writeFileSync(path.join(dir, 'ladder.u32'), Buffer.from(out.buffer)); fs.writeFileSync(path.join(dir, 'ladder.json'), JSON.stringify(ladder));
