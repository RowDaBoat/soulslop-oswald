// Painted tiles for the room of the retro look:   node art/smith/retro_room.mjs [--sheet FILE]        (a new dungeon.glb with other banners: run it again)
// Every tile is drawn texel by texel with the rules of a console artist: a short ramp of flat tones, a light upper edge, a dark lower one, ink in the joints, clusters instead of noise. All of them tile.
// Floor, walls and mouldings are not here: their stones are modelled one by one and get their picture in src/render/materials/retro.room.ts. Colours below are sRGB, dark to light.
import { fileURLToPath } from 'node:url'; import fs from 'node:fs'; import path from 'node:path'; import sharp from 'sharp';
import { NodeIO } from '@gltf-transform/core'; import { ALL_EXTENSIONS } from '@gltf-transform/extensions'; import { MeshoptDecoder } from 'meshoptimizer';
const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '../..'), OUT = path.join(ROOT, 'public/assets/retro');

/** the game reads this list, so that it never asks for a picture that does not exist */
export function writeList() {
  const all = fs.readdirSync(OUT).filter(f => f.endsWith('.png')).map(f => f.slice(0, -4)); // `retro_x` was drawn by hand for this look and is shown instead of `x`
  fs.writeFileSync(path.join(OUT, 'list.json'), JSON.stringify(all.filter(n => !all.includes('retro_' + n)).sort()));
}

/** repeatable random numbers */
const random = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const hex = h => [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16));

class Tile {
  /** ramps: { name: 'hex hex …' } */
  constructor(w, h, seed, ramps) {
    this.w = w; this.h = h; this.rnd = random(seed); this.ramps = Object.fromEntries(Object.entries(ramps).map(([k, v]) => [k, v.split(' ').map(hex)]));
    this.ramp = new Array(w * h).fill(Object.keys(ramps)[0]); this.tone = new Int8Array(w * h);
  }
  at(x, y) { return ((y % this.h + this.h) % this.h) * this.w + ((x % this.w + this.w) % this.w); }
  set(x, y, tone, ramp) { const i = this.at(x, y); this.tone[i] = tone; if (ramp) this.ramp[i] = ramp; }
  add(x, y, d) { this.tone[this.at(x, y)] += d; }
  between(a, b) { return a + this.rnd() * (b - a); }
  int(a, b) { return Math.floor(this.between(a, b + 1)); }
  chance(p) { return this.rnd() < p; }
  /** soft noise with cells of `c` texels that tiles, 0..1 */
  clouds(c, d = c) {
    const m = Math.round(this.w / c), n = Math.round(this.h / d), L = Array.from({ length: m * n }, this.rnd), g = (x, y) => L[((y % n + n) % n) * m + ((x % m + m) % m)], s = t => t * t * (3 - 2 * t);
    return (x, y) => { const u = x / c, v = y / d, i = Math.floor(u), j = Math.floor(v), a = s(u - i), b = s(v - j); return (g(i, j) * (1 - a) + g(i + 1, j) * a) * (1 - b) + (g(i, j + 1) * (1 - a) + g(i + 1, j + 1) * a) * b; };
  }
  /** a crack: ink with a light lip below it */
  crack(x, y, length, angle, wild = 1.4, ink = 1) {
    for (let k = 0; k < length; k++) { const X = Math.round(x), Y = Math.round(y); this.set(X, Y, ink); const b = this.at(X, Y + 1); if (this.tone[b] > ink + 1) this.tone[b]++; angle += (this.rnd() - .5) * wild; x += Math.cos(angle); y += Math.sin(angle); }
  }
  /** a drawing: one character per texel, digits = tones, '.' = leave. `flip` mirrors it */
  sprite(x, y, rows, ramp, { flip = false, shift = 0 } = {}) {
    rows.forEach((r, j) => [...(flip ? [...r].reverse().join('') : r)].forEach((c, i) => { if (c !== '.') this.set(x + i, y + j, Math.max(0, +c + (+c > 1 ? shift : 0)), ramp); }));
  }
  async png() {
    const d = Buffer.alloc(this.w * this.h * 3);
    for (let i = 0; i < this.w * this.h; i++) { const r = this.ramps[this.ramp[i]]; d.set(r[Math.min(r.length - 1, Math.max(0, this.tone[i]))], i * 3); }
    return sharp(d, { raw: { width: this.w, height: this.h, channels: 3 } }).png({ palette: true, compressionLevel: 9 }).toBuffer();
  }
}

/** courses of stones. `ramp()` picks the colour family of a stone, `calm` = fewer tones for things that are only seen from afar */
function courses(T, heights, [least, most], ramp, { calm = false, crooked = 0 } = {}) {
  const big = T.clouds(16), small = T.clouds(4); let y0 = 0;
  for (const h of heights) {
    const cuts = []; let x = T.int(0, most); const start = x; while (x < start + T.w) { cuts.push(x); x += T.int(least, most); } if (start + T.w - cuts.at(-1) < least * .6) cuts.pop();
    cuts.forEach((a, k) => {
      const b = (cuts[k + 1] ?? start + T.w) - 1, fam = ramp(), base = 4 + (T.chance(.2) ? -1 : T.chance(.16) ? 1 : 0), sink = crooked && T.chance(crooked) ? 1 : 0, cut = [0, 0, 0, 0].map(() => T.chance(.55));
      for (let y = y0; y < y0 + h; y++) for (let x = a; x <= b; x++) {
        const top = y - y0 - sink, low = y0 + h - 2 - y, left = x - a, right = b - 1 - x; if (top < 0 || low < 0 || right < 0) { T.set(x, y, 0, fam); continue; }
        if (!calm && ((cut[0] && !top && !left) || (cut[1] && !top && !right) || (cut[2] && !low && !left) || (cut[3] && !low && !right))) { T.set(x, y, 0, fam); continue; }
        const v = big(x, y) * .55 + small(x, y) * .45, n = v < .37 ? -1 : v > .66 ? 1 : 0; let t = base + (calm ? Math.min(n, 0) : n);
        if (!top) t += n < 0 ? 0 : calm ? 1 : 2; else if (!low) t -= calm ? 1 : 2; if (!calm && !left && n >= 0) t++; if (!calm && !right) t--; T.set(x, y, Math.max(1, t), fam);
      }
    });
    y0 += h;
  }
}
/** picks 'a' most of the time */
const mostly = (T, a, others, p = .3) => () => T.chance(p) ? others[Math.floor(T.rnd() * others.length)] : a;

const PAINT = {
  /** rubble behind the bars, in the niches and in the breach. 2.4 m */
  env_masonry() {
    const T = new Tile(64, 64, 11, { wall: '140a2c 2a1c56 44306e 5f468e 7a5eac 977cc6 b69ee0 e0d0fa', blue: '140a2c 26245c 3c3c7e 5454a0 7070ba 8f94d2 b0b8ea dce4fc', rose: '140a2c 361c4a 54306a 724684 8e5e9e ac7cb8 cc9ed0 f0d0ea' });
    courses(T, [8, 7, 10, 8, 6, 9, 8, 8], [8, 17], mostly(T, 'wall', ['blue', 'rose'], .34), { crooked: .3 });
    for (let i = 0; i < 4; i++) T.crack(T.int(0, 63), T.int(0, 63), T.int(6, 12), T.between(0, 6.28)); return T;
  },
  /** the webs of the vault, far above: long courses, quiet. 1.9 m */
  env_vault() {
    const T = new Tile(48, 48, 5, { wall: '281a50 3c2872 4c3690 5e47a6 7259ba 8a70cc', blue: '281a50 342e78 424096 5452ae 6864c4 807ed6' });
    courses(T, [8, 8, 8, 8, 8, 8], [10, 20], mostly(T, 'wall', ['blue'], .3), { calm: true }); for (let i = 0; i < T.tone.length; i++) T.tone[i] = Math.max(0, T.tone[i] - 1); return T;
  },
  /** old plaster with the red bricks and roses that somebody painted on it with a brush. 2.4 m */
  env_plaster() {
    const T = new Tile(64, 64, 23, { lime: '3a2a62 5c4886 8270ac a290c6 beaedc d6caee eee6fc', red: '5a1c4c 7c2856 a03a62 b84e70 cc6a84' }), big = T.clouds(16), small = T.clouds(4), worn = T.clouds(21.34);
    const age = (x, y) => worn(x, y) * .7 + small(x, y) * .3;
    for (let y = 0; y < 64; y++) for (let x = 0; x < 64; x++) { const v = big(x, y) * .6 + small(x, y) * .4; T.set(x, y, v < .32 ? 3 : v > .72 ? 5 : 4, 'lime'); }
    const red = (x, y, t) => { if (age(x, y) < .60) T.set(x, y, t, 'red'); };
    for (let r = 0; r < 4; r++) for (let x = 0; x < 64; x++) red(x, r * 16, 3);
    for (let r = 0; r < 4; r++) for (let c = 0; c < 2; c++) { const x0 = c * 32 + (r % 2) * 16; for (let y = 1; y < 16; y++) red(x0, r * 16 + y, 3); ['..3..', '.323.', '32123', '.323.', '..3..', '..1..', '.11..'].forEach((s, j) => [...s].forEach((k, i) => { if (k !== '.') red(x0 + 14 + i, r * 16 + 5 + j, +k); })); }
    for (let i = 0; i < 7; i++) { let x = T.int(0, 63), y = T.int(0, 63); const n = T.int(5, 14); for (let k = 0; k < n; k++) { for (let q = 0; q < T.int(2, 5); q++) { T.set(x + q, y, 2, 'lime'); if (!k) T.set(x + q, y - 1, 5, 'lime'); } y++; x += T.int(-1, 1); } }
    for (let i = 0; i < 5; i++) { const x = T.int(0, 63), y = T.int(0, 63), n = T.int(8, 16), a = T.between(.6, 2.4); T.ramp[T.at(x, y)] = 'lime'; T.crack(x, y, n, a, 1.6, 1); } return T;
  },
  /** the ossuary: shelves of skulls, larger than life so that they read from across the hall, between stacks of thigh bones seen from their ends. 2.74 m */
  env_bonewall() {
    const T = new Tile(128, 128, 3, { bone: '1a0c26 3c1f3c 6e4048 a87c60 dcbc8a f6e2b6 fffae0', pale: '1a0c26 38243e 62505c 98847a ccbc9c eee2c2 ffffee', rust: '1a0c26 401a34 7a3632 b06a3a dc9e58 f2cc8c fff2c4' });
    const FACE = ['.5666665554.', '566666555543', '566655555543', '500055500043', '500055500043', '500055500043', '550555550443', '.5555005544.', '..55500554..'], CLEFT = ['.5666165554.', '566616555543', '566165555543', ...FACE.slice(3)];
    const JAW = ['..43434343..', '..32323232..'], SKULLS = [['...555555...', '..56666554..', ...FACE, ...JAW], ['...551555...', '..56616554..', ...CLEFT, ...JAW], ['...555555...', '..56666554..', ...FACE, '...2222222..']];
    const KNOB = [['.443.', '45432', '44332', '.221.'], ['.43..', '45432', '43332', '..21.'], ['..43.', '45443', '43332', '.221.']], fam = () => T.chance(.2) ? 'rust' : T.chance(.4) ? 'pale' : 'bone';
    for (let s = 0; s < 4; s++) {
      const y0 = s * 32;
      for (let r = 0; r < 5; r++) for (let x = (r % 2) * 2 + T.int(0, 1), n = 0; n < 25; n++, x += 5) { if (T.chance(.05)) continue; T.sprite(x + (T.chance(.2) ? 1 : 0), y0 + 13 + r * 4, KNOB[T.int(0, 2)], T.chance(.3) ? 'pale' : 'bone', { flip: T.chance(.5), shift: T.chance(.4) ? -2 : -1 }); } // the long bones stay dark, so that the rows of skulls are what one sees across the hall
      for (let x = 0; x < 128; x++) T.set(x, y0 + 13, 0);
      for (let k = 0; k < 10; k++) { const x = Math.round(k * 12.8); if (T.chance(.08)) continue; T.sprite(x, y0 + (T.chance(.3) ? 1 : 0), SKULLS[T.chance(.55) ? 0 : T.int(1, 2)], fam(), { flip: T.chance(.5), shift: T.chance(.2) ? -1 : 0 }); }
    } return T;
  },
  /** planks, along x. 1.36 m */
  env_wood() {
    const T = new Tile(64, 64, 17, { wood: '180a1e 33162c 552838 783c3c 9a5842 bc7c50 dca86c', old: '180a1e 2e1a34 4a3044 684850 86645c a6846c c8a888' });
    for (let p = 0; p < 8; p++) {
      const y0 = p * 8, fam = T.chance(.3) ? 'old' : 'wood', base = T.int(3, 4), grain = T.clouds(16, 2), joint = T.int(0, 63);
      for (let y = 0; y < 8; y++) for (let x = 0; x < 64; x++) { const g = grain(x, y0 + y), n = g < .34 ? -1 : g > .68 ? 1 : 0; T.set(x, y0 + y, y === 7 ? 0 : Math.max(1, base + n + (!y ? 1 : y === 6 ? -1 : 0)), fam); }
      for (let y = 0; y < 7; y++) { T.set(joint, y0 + y, 0, fam); T.add(joint + 1, y0 + y, 1); }
      for (const d of [-3, 4]) { T.set(joint + d, y0 + 3, 5, 'old'); T.set(joint + d, y0 + 4, 1, 'old'); }
      if (T.chance(.6)) { const x = joint + T.int(14, 48); ['.11.', '1331', '.11.'].forEach((s, j) => [...s].forEach((c, i) => { if (c !== '.') T.set(x + i, y0 + 2 + j, +c, fam); })); }
    } return T;
  },
  /** roots that have pushed through the vault */
  env_root() {
    const T = new Tile(32, 32, 29, { root: '120a1e 261a2e 40303a 5c4a42 7a684c 9c8a5c' }), g = T.clouds(16, 4);
    for (let y = 0; y < 32; y++) for (let x = 0; x < 32; x++) { const v = g(x, y); T.set(x, y, v < .3 ? 1 : v < .55 ? 2 : v < .78 ? 3 : 4, 'root'); } return T;
  },
  /** bars, hinges, chains: black iron, a few worn spots shine, a few have rusted. .8 m */
  env_iron() {
    const T = new Tile(32, 32, 41, { iron: '0a0614 1c1630 322a4e 4a4070 685c8c 8c82ae c8c0e0', rust: '1c0a16 3a1420 5e2420 84381e aa5a24 cc8438 f0b868' }), g = T.clouds(8), r = T.clouds(8);
    for (let y = 0; y < 32; y++) for (let x = 0; x < 32; x++) { const v = g(x, y); T.set(x, y, v < .35 ? 3 : v < .72 ? 4 : 5, r(x, y) > .70 ? 'rust' : 'iron'); }
    for (let i = 0; i < 16; i++) { const x = T.int(0, 31), y = T.int(0, 31); T.set(x, y, 6); T.set(x + 1, y, 6); T.set(x, y + 1, 1); T.set(x + 1, y + 1, 1); } return T;
  },
  /** earth where a flagstone is missing: pebbles with a light side. 1.6 m */
  env_dirt() {
    const T = new Tile(48, 48, 31, { earth: '0a0c22 141a38 20284c 303a60 455076 62709a 8a9cc0', stone: '0a0c22 16304c 24486a 3a6686 5a88a0 84b0bc b4d8d4' }), g = T.clouds(12), s = T.clouds(4);
    for (let y = 0; y < 48; y++) for (let x = 0; x < 48; x++) { const v = g(x, y) * .6 + s(x, y) * .4; T.set(x, y, v < .4 ? 3 : v < .64 ? 4 : 5, 'earth'); }
    for (let i = 0; i < 40; i++) { const k = T.int(0, 3), x = T.int(0, 47), y = T.int(0, 47), P = [['65', '43', '00'], ['565', '543', '.00'], ['.65.', '6543', '5432', '.00.'], ['5', '1']][k]; T.sprite(x, y, P, T.chance(.5) ? 'stone' : 'earth', { flip: T.chance(.3) }); } return T;
  },
  /** .76 m */
  env_straw() {
    const T = new Tile(32, 32, 37, { straw: '2a1430 56303a 8a5a34 ba8a3c dcb454 f4dc88' }); T.tone.fill(1);
    for (let i = 0; i < 150; i++) { const x = T.int(0, 31), y = T.int(0, 31), n = T.int(4, 9), t = T.int(2, 5), lean = T.chance(.25) ? T.chance(.5) ? 1 : -1 : 0; for (let k = 0; k < n; k++) T.set(x + Math.round(k * lean * .4), y + k, k === n - 1 ? Math.max(1, t - 2) : t); } return T;
  },
  /** .5 m, the glow comes from the lamp light and from the sparks above it */
  env_coal() {
    const T = new Tile(16, 16, 43, { coal: '0a0410 1c0c20 341a30 542a3a', ember: '5a0a14 a82410 ec6a14 ffc040' }); for (let i = 0; i < 34; i++) { const x = T.int(0, 15), y = T.int(0, 15), hot = T.chance(.4); T.sprite(x, y, hot ? ['.21', '321', '21.'] : ['.32', '321', '21.'], hot ? 'ember' : 'coal'); } return T;
  },
  /** What the windows show, 24 x 10 m, painted for a wall that stands four metres behind them. Whoever stands in the middle of the hall sees the moon behind the castle on the left and the watchtower on the right.
   *  Everything in front of the sky is violet (more red than green), the game lets clouds and stars pass behind it */
  env_sky() {
    const W = 384, H = 160, T = new Tile(W, H, 61, { sky: '0a1450 0c1e68 0e2c84 1040a0 1258b8 1876cc 2898dc 58bce8', moon: '64a8cc 94cce0 c4ecf0 f0fffa ffffff', far: '1c1a58 2a2672 3e3a92', near: '0e0a26 16103a 2c2662 4a4696', lamp: '7a3010 f08c1c ffe070' });
    const BAY = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5], grain = (x, y) => (BAY[(y & 3) * 4 + (x & 3)] + .5) / 16 - .5, MX = 80, MY = 66, R = 15;
    // the sky gets lighter towards the ground and around the moon, with dithered seams between the tones
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const d = Math.hypot(Math.min(Math.abs(x - MX), W - Math.abs(x - MX)), y - MY) / R, v = 1.2 + 4.4 * Math.min(1, y / 125) ** 1.5 + 2.6 * Math.max(0, 1 - (d - 1) / 1.7) ** 1.6; T.set(x, y, Math.max(0, Math.min(7, Math.round(v + grain(x, y) * .9))), 'sky'); }
    // the moon: lit from the upper right, with its seas
    const seas = [[-5, -4, 4.4], [2, -8, 2.6], [5, 1, 3.6], [-3, 5, 3.0], [-9, 2, 2.2], [3, 8, 2.4], [9, -4, 1.8]];
    for (let y = -R; y <= R; y++) for (let x = -R; x <= R; x++) { const d = Math.hypot(x, y); if (d > R + .3) continue; let k = d > R - 1.4 ? 2 : 3; for (const [a, b, r] of seas) { const e = Math.hypot(x - a, y - b) / r; if (e < 1) k = e > .72 && x - a + b - y > 0 ? 2 : 1; } if (x - y < -R * 1.05) k = Math.max(0, k - 1); T.set(MX + x, MY + y, k, 'moon'); }
    // ranges of hills far away, a wood in front of them
    const ridge = (base, high, cell, tone, lit, ramp) => { const a = T.clouds(cell, H), b = T.clouds(cell / 4, H); for (let x = 0; x < W; x++) { const top = Math.round(H - base - high * (a(x, 0) * .72 + b(x, 0) * .28)); for (let y = top; y < H; y++) T.set(x, y, y === top ? lit : tone, ramp); } };
    ridge(20, 34, 48, 1, 2, 'far'); ridge(16, 20, 32, 0, 1, 'far');
    const lamp = (x, y, h = 2) => { for (let j = 0; j < h; j++) { T.set(x, y + j, j ? 1 : 2, 'lamp'); T.set(x + 1, y + j, 1, 'lamp'); } };
    /** `side` = where the moon stands: that edge is lit */
    const tower = (x0, w, top, roof, side, lamps = []) => {
      for (let y = top; y < H; y++) for (let x = 0; x < w; x++) T.set(x0 + x, y, (side > 0 ? x === w - 1 : x === 0) ? 3 : (side > 0 ? x === w - 2 : x === 1) ? 2 : 1, 'near');
      if (roof) { for (let j = 0; j <= roof; j++) { const h = (w / 2 + 1.4) * (1 - j / roof), c = x0 + (w - 1) / 2; for (let x = Math.ceil(c - h); x <= Math.floor(c + h); x++) T.set(x, top - j, j === 0 ? 0 : (side > 0 ? x > c + h - 1.2 : x < c - h + 1.2) ? 3 : 1, 'near'); } }
      else for (let x = -1; x <= w; x++) { T.set(x0 + x, top, 2, 'near'); if ((x + 1) % 3 !== 2) { T.set(x0 + x, top - 1, 3, 'near'); T.set(x0 + x, top - 2, 3, 'near'); } }
      for (const [x, y, h] of lamps) lamp(x0 + x, top + y, h);
    };
    const wall = (x0, x1, top) => { for (let x = x0; x < x1; x++) for (let y = top - (x % 4 < 2 ? 2 : 0); y < H; y++) T.set(x, y, y < top + (x % 4 < 2 ? -1 : 1) ? 2 : 1, 'near'); };
    // the castle: its tallest tower cuts into the moon
    wall(46, 116, 126); tower(98, 9, 106, 17, -1, [[3, 9, 3], [5, 22]]); tower(50, 8, 114, 13, 1, [[3, 8, 3]]); tower(63, 9, 86, 22, 1, [[3, 8, 3], [5, 22, 3], [2, 38]]); tower(76, 15, 117, 0, 1, [[3, 9, 3], [8, 9, 3], [5, 22]]); tower(110, 6, 118, 10, -1, [[2, 7]]);
    // the watchtower on its rock, and a ruin beside it
    for (let x = 270; x < 345; x++) { const d = Math.abs(x - 306) / 37, top = Math.round(H - 20 - 26 * Math.max(0, 1 - d ** 1.5) - (x * 7 % 5) * .8 * (d > .15)); for (let y = top; y < H; y++) T.set(x, y, y === top ? 3 : (x * 5 + y * 3) % 11 === 0 && y < top + 12 ? 2 : 1, 'near'); }
    tower(301, 10, 80, 18, 1, [[4, 8, 3], [3, 24]]); tower(322, 8, 110, 0, 1); for (let x = 326; x < 331; x++) for (let y = 106; y < 110 + (x - 326) * 2; y++) T.set(x, y, Math.max(0, Math.round(1.2 + 4.4 * (y / 125) ** 1.5)), 'sky');
    // smaller places along the way, seen from the sides of the hall
    for (const [x, w, top, roof] of [[140, 7, 120, 12], [152, 9, 126, 0], [196, 6, 114, 14], [226, 8, 122, 11], [238, 6, 128, 9], [360, 7, 117, 13], [16, 8, 121, 12]]) tower(x, w, top, roof, x < 230 ? -1 : 1, [[2, 7]]);
    const firs = T.clouds(12, H); for (let x = 0; x < W; x++) { const top = Math.round(H - 10 - 8 * firs(x, 0) - Math.abs((x * 5 % 9) - 4) * 1.6); for (let y = top; y < H; y++) T.set(x, y, 0, 'near'); }
    return T;
  },
};

/** the banners keep the layout of the woven ones: their red in three folds of tone, their gold as clean lines of whole texels. Sun, crown and lozenges are drawn new and bold, they must read from the other end of the hall */
async function banner() {
  await MeshoptDecoder.ready; const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder }), woven = (await io.read(path.join(ROOT, 'public/assets/env/dungeon.glb'))).getRoot().listMaterials().find(m => m.getName() === 'env_cloth').getBaseColorTexture().getImage();
  const n = 96, { data, info } = await sharp(woven).removeAlpha().raw().toBuffer({ resolveWithObject: true }), k = info.width / n, T = new Tile(n, n, 51, { red: '2a0620 6a0c28 a8142c d8242e f24a38 ff7a54', gold: '5a200c 9a5210 e09c1c ffd048 fff4b0' }), fold = T.clouds(12, 48);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    let gold = 0, c = 0; for (let j = 0; j < k; j += 2) for (let i = 0; i < k; i += 2) { const o = ((y * k + j | 0) * info.width + (x * k + i | 0)) * 3; c++; if (data[o + 1] > 88 && data[o + 1] > data[o] * .55) gold++; }
    const f = fold(x, y), t = f < .3 ? 2 : f > .74 ? 4 : 3; if (gold / c > .30) T.set(x, y, t < 3 ? 2 : 3, 'gold'); else T.set(x, y, t, 'red');
  }
  // the woven border is worn into dashes. A row or column that is mostly gold becomes one line again
  const whole = (length, breadth, at) => { for (let b = 0; b < breadth; b++) { const g = []; for (let a = 0; a < length; a++) if (T.ramp[at(a, b)] === 'gold') g.push(a); if (g.length > length * .22 && g.length > (g.at(-1) - g[0]) * .45) for (let a = g[0]; a <= g.at(-1); a++) { T.ramp[at(a, b)] = 'gold'; T.tone[at(a, b)] = 3; } } };
  whole(n, n, (y, x) => y * n + x); whole(n / 2, n, (x, y) => y * n + x);
  for (let y = 8; y < 70; y++) for (let x = 7; x < 42; x++) { const i = y * n + x; if (T.ramp[i] === 'gold') { T.ramp[i] = 'red'; T.tone[i] = 3; } }
  const cx = 24, cy = 36, G = (x, y, t) => T.set(x, y, t, 'gold');
  for (let y = -20; y <= 20; y++) for (let x = -20; x <= 20; x++) {
    const r = Math.hypot(x, y), a = (Math.atan2(y, x) / Math.PI * 6 + 12) % 1, ray = Math.min(a, 1 - a) * r * .52, lit = x + y < 0 ? 1 : 0;
    if (r < 7.4) G(cx + x, cy + y, r > 5.8 ? 1 : 2 + lit); else if (r > 9.2 && r < 11.4) G(cx + x, cy + y, 2 + lit); else if (r >= 11.4 && r < 18.6 && ray < (18.6 - r) * .27 + .2) G(cx + x, cy + y, 2 + lit);
  }
  T.sprite(cx - 3, cy - 3, ['1.111.1', '.11111.', '1111111', '1.111.1', '..1.1..', '..111..'], 'gold'); T.sprite(cx - 6, 9, ['3.....3.....3', '33...333...33', '333.33333.333', '3333333333333', '2222222222222', '1112111211121'], 'gold');
  for (const x of [cx - 10, cx, cx + 10]) T.sprite(x - 2, 60, ['..3..', '.332.', '33222', '.221.', '..1..'], 'gold');
  // a line of gold throws a shadow on the cloth below it
  for (let i = 0; i < n * n; i++) if (T.ramp[i] === 'red' && i >= n && T.ramp[i - n] === 'gold') T.tone[i] = Math.max(1, T.tone[i] - 1); return T;
}

/** The front of the knight's shield. In his own picture it is worn, scratched and rusty, at the forty pixels it has here that is mud. So it is painted new: crimson like the cape, a clean golden line, his white tower. The sun in relief gets back the gold that is worn off it. Grip, straps and wood stay as they are */
async function shield() {
  const { data, info } = await sharp(path.join(OUT, 'shield.png')).removeAlpha().raw().toBuffer({ resolveWithObject: true }), W = info.width, T = new Tile(W, W, 77, { red: '2a0614 52081c 860c24 b8142c de2834 fa5a50', steel: '1a1424 34303f 5c5a68 8c8c9a c0c2cc f0f2f6', gold: '451606 83390a b8700f e09c1c f8cc48 fff2b0', ivory: '3a2a3a 6e5c68 a8948c dcc8a4 f6e8c4 fffbe8' }), fold = T.clouds(16);
  // its outline: what is not black from the left edge on, mirrored
  const left = y => { for (let x = 0; x < 34; x++) { const i = (y * W + x) * 3; if (data[i] + data[i + 1] + data[i + 2] > 96) return x; } return 34; };
  const L = [], R = []; for (let y = 0; y < W; y++) { L[y] = y < 40 ? 0 : Math.max(left(y), L[y - 1]); R[y] = 67 - L[y]; }
  const crest = x => 41.5 - 3.4 * Math.cos((x - 33.5) / 33.5 * Math.PI * 2) + (Math.abs(x - 33.5) > 27 ? -1 : 0), inside = (x, y) => y >= crest(x) - 6 && y <= 126 && x >= L[y] && x <= R[y], out = Buffer.from(data);
  /** how far it is to the edge, in texels */
  const depth = (x, y) => { for (let r = 1; r < 9; r++) for (let k = 0; k < 16; k++) { const a = k / 16 * Math.PI * 2; if (!inside(Math.round(x + Math.cos(a) * r), Math.round(y + Math.sin(a) * r))) return r; } return 9; };
  for (let y = 34; y < W; y++) for (let x = 0; x < 68; x++) {
    if (!inside(x, y)) continue; const d = depth(x, y), lit = (33 - x) * .020 + (74 - y) * .017;
    if (d < 6) T.set(x, y, d < 2 ? 2 : d < 4 ? (lit > -.15 ? 4 : 3) : 1, 'steel'); else if (d < 8) T.set(x, y, d < 7 ? (lit > 0 ? 4 : 3) : 2, 'gold');
    else T.set(x, y, Math.max(1, Math.min(5, Math.round(3.1 + lit * 1.35 + (fold(x, y) - .5) * 1.1 + ((x + y) % 2 ? .16 : -.16)))), 'red');
  }
  for (const y of [47, 66, 84, 99, 112]) for (const x of [L[y] + 4, R[y] - 4]) { T.set(x, y, 5, 'gold'); T.set(x, y + 1, 1, 'gold'); }
  // the shadow of the sun, then the tower on its hill
  for (let y = 44; y < 82; y++) for (let x = 14; x < 56; x++) { const r = Math.hypot(x - 34.5, y - 63.5); if (r < 15 && T.ramp[y * W + x] === 'red') T.tone[y * W + x] = Math.max(1, T.tone[y * W + x] - 1); }
  T.sprite(28, 84, ['.54..54..43..', '.54..54..43..', '.5454554.43..', '.5544444443..', '..55444433...', '..54444433...', '..54411433...', '..54411433...', '..54444433...', '..55444433...', '..54444433...', '..54444333...', '.555444433...', '.5544444433..', '.5544114433..', '.5541111433..', '.5541111433..', '55441111433..', '55441111433..', '55441111443..'], 'ivory');
  for (let x = 20; x < 49; x++) { const h = Math.round(104 - 2.4 * Math.cos((x - 33) / 15 * Math.PI)); for (let y = h; y < h + 3; y++) if (T.ramp[y * W + x] === 'red' && x > L[y] + 8 && x < R[y] - 8) T.set(x, y, y === h ? 4 : 2, 'gold'); }
  // three old blows
  for (const [x, y, n, a] of [[47, 52, 15, 2.2], [14, 78, 12, .5], [42, 92, 9, 1.0]]) { let X = x, Y = y; for (let k = 0; k < n; k++) { const i = Math.round(Y) * W + Math.round(X); if (T.ramp[i] === 'red') { T.tone[i] = 0; if (T.ramp[i + W] === 'red' && T.tone[i + W] > 1) T.tone[i + W] = 5; } X += Math.cos(a); Y += Math.sin(a); } }
  for (let y = 34; y < W; y++) for (let x = 0; x < 68; x++) if (inside(x, y)) { const i = y * W + x, r = T.ramps[T.ramp[i]]; out.set(r[Math.max(0, Math.min(r.length - 1, T.tone[i]))], i * 3); }
  for (let y = 20; y < 31; y++) for (let x = 4; x < 66; x++) { const i = (y * W + x) * 3, l = (data[i] + data[i + 1] + data[i + 2]) / 3; if (l > 34 && data[i + 2] > data[i]) out.set(T.ramps.gold[l < 70 ? 1 : l < 105 ? 2 : l < 135 ? 3 : 4], i); }
  return { w: W, h: W, png: () => sharp(out, { raw: { width: W, height: W, channels: 3 } }).png({ compressionLevel: 9 }).toBuffer() };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const a = process.argv.slice(2), sheet = a.includes('--sheet') ? a[a.indexOf('--sheet') + 1] : null; fs.mkdirSync(OUT, { recursive: true }); const all = [];
  for (const [name, paint] of Object.entries(PAINT)) all.push([name, paint()]); all.push(['env_cloth', await banner()], ['retro_shield', await shield()]);
  for (const [name, T] of all) { const b = await T.png(); fs.writeFileSync(path.join(OUT, name + '.png'), b); console.log('  retro', (name + '.png').padEnd(20), T.w + 'x' + T.h, b.length, 'bytes'); } writeList();
  if (sheet) { const S = 384, C = 4, cells = await Promise.all(all.map(async ([, T], i) => { const one = await T.png(), m = await sharp({ create: { width: T.w * 2, height: T.h * 2, channels: 3, background: '#000' } }).composite([[0, 0], [1, 0], [0, 1], [1, 1]].map(([x, y]) => ({ input: one, left: x * T.w, top: y * T.h }))).png().toBuffer(); return { input: await sharp(m).resize(S, S, { kernel: 'nearest' }).png().toBuffer(), left: (i % C) * (S + 6), top: Math.floor(i / C) * (S + 6) }; }));
    await sharp({ create: { width: C * (S + 6), height: Math.ceil(all.length / C) * (S + 6), channels: 3, background: '#000' } }).composite(cells).png().toFile(sheet); }
}
