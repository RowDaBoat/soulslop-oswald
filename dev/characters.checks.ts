/** Automated checks of the character runtime. They drive real characters without drawing. Run: node dev/characters.check.mjs [name,name] */
import * as THREE from 'three/webgpu';
import type { ClipLibrary, Frame, World } from '../src/core/types';
import { CFG } from '../src/core/config';
import { Character } from '../src/characters';
import { prepareClips } from '../src/characters/clips';
import { asset, instantiate, loadGLB, loadLibrary, restReader } from '../src/characters/model';
import { Rig } from '../src/characters/rig';
import { qAngle, qInvMul, qMul, qPow, qMulInv, vRotInv } from '../src/characters/qmath';

export interface Result { name: string; ok: boolean; info: string }
type Id = 'knight' | 'oswald'; const IDS: Id[] = ['knight', 'oswald'];
const DEG = 180 / Math.PI;

/* ----------------------------------------------------------------- helpers */
/** Clips with root motion that is easy to reason about: a lunge with a curve in it, a step that turns the body, and a loop that never stops. */
function synthetic(rig: Rig): { clips: THREE.AnimationClip[]; lib: ClipLibrary['clips'] } {
  const i = rig.need('root'), q0 = new THREE.Quaternion().fromArray(rig.restQ as unknown as number[], i * 4), p0 = new THREE.Vector3().fromArray(rig.restP as unknown as number[], i * 3);
  const make = (name: string, d: number, f: (t: number) => [number, number, number]) => {
    const n = Math.round(d * 60) + 1, t: number[] = [], P: number[] = [], Q: number[] = []; const q = new THREE.Quaternion(), up = new THREE.Vector3(0, 1, 0);
    for (let k = 0; k < n; k++) { const s = k / 60, [x, z, yaw] = f(s); t.push(s); P.push(p0.x + x, p0.y, p0.z + z); q.setFromAxisAngle(up, yaw).multiply(q0); Q.push(q.x, q.y, q.z, q.w); }
    return new THREE.AnimationClip(name, d, [new THREE.VectorKeyframeTrack('root.position', t, P), new THREE.QuaternionKeyframeTrack('root.quaternion', t, Q)]);
  };
  const ease = (u: number) => u < 0 ? 0 : u > 1 ? 1 : u * u * (3 - 2 * u);
  return {
    clips: [make('t_lunge', 1, t => [.3 * Math.sin(t * Math.PI) * .5, 1.2 * ease((t - .2) / .3), 0]), make('t_turn', .8, t => [0, .4 * ease(t / .8), Math.PI / 2 * ease(t / .8)]), make('t_loop', .7, t => [.05 * Math.sin(t / .7 * 2 * Math.PI), 1.4 * t, 0]), make('t_spin', 1, t => [0, .5 * t, 2 * Math.PI * ease(t)])],
    lib: { t_lunge: { duration: 1, loop: false, speed: 0, events: [] }, t_turn: { duration: .8, loop: false, speed: 0, events: [] }, t_loop: { duration: .7, loop: true, speed: 0, events: [{ t: 0, n: 'whoosh' }, { t: .35, n: 'step_l' }, { t: .7, n: 'step_r' }] }, t_spin: { duration: 1, loop: false, speed: 0, events: [] } },
  };
}
const world = { scene: new THREE.Scene(), render: { adopt() {} } } as unknown as World;
/** a character of its own, with the synthetic clips added and nothing shown */
async function make(id: Id, dressed = false): Promise<Character> {
  const [m, a, l] = await Promise.all([loadGLB(asset(`characters/${id}.glb`)), loadGLB(asset(`anims/${id}.glb`)), loadLibrary(asset(`anims/${id}.json`))]);
  if (dressed) { const { loadCharacter } = await import('../src/characters'); return await loadCharacter(id, world) as Character; }
  const scene = instantiate(m.scene), rig = new Rig(scene), syn = synthetic(rig); return new Character(id, scene, rig, prepareClips([...a.animations, ...syn.clips], { ...l, clips: { ...l.clips, ...syn.lib } }, rig), id === 'oswald' ? CFG.bossScale : 1);
}
/** puts the bones where they were when cloth and armour were modelled */
const asModelled = (c: Character) => { c.rig.write(c.rig.restQ, c.rig.restP); c.root.updateMatrixWorld(true); };
/** the outside of the head in the frame of its bone, as x, y, z, x, y, z ... */
function helmet(c: Character): number[] {
  asModelled(c); const h = c.rig.need('head'), out: number[] = [], v = new THREE.Vector3(), q = new THREE.Quaternion().fromArray(c.rig.restMQ as unknown as number[], h * 4).invert(), o = new THREE.Vector3().fromArray(c.rig.restMP as unknown as number[], h * 3);
  c.scene.traverse(x => { const s = x as THREE.SkinnedMesh; if (!s.isSkinnedMesh) return; const read = restReader(s, c.scene), { skinIndex: si, skinWeight: sw } = s.geometry.attributes; for (let i = 0; i < si.count; i++) if (sw.getX(i) > .5 && s.skeleton.bones[si.getX(i)]?.name === 'head') out.push(...read(i, v).sub(o).applyQuaternion(q).toArray()); }); return out;
}
/** the rearmost point (smallest z) of a sheet of triangles in every cell of a raster over width and height */
const G = .006, cell = (x: number, y: number) => Math.round(x / G) * 4096 + Math.round(y / G);
function raster(P: ArrayLike<number>, cols: number, rows: number, first: number): Map<number, number> {
  const m = new Map<number, number>(); for (let r = first; r + 1 < rows; r++) for (let c = 0; c + 1 < cols; c++) { const i = r * cols + c; for (const [a, b, d] of [[i, i + 1, i + cols], [i + 1, i + cols + 1, i + cols]]) {
    const x0 = P[a * 3], y0 = P[a * 3 + 1], x1 = P[b * 3] - x0, y1 = P[b * 3 + 1] - y0, x2 = P[d * 3] - x0, y2 = P[d * 3 + 1] - y0, det = x1 * y2 - x2 * y1; if (Math.abs(det) < 1e-10) continue;
    for (let gx = Math.ceil((x0 + Math.min(0, x1, x2)) / G); gx * G <= x0 + Math.max(0, x1, x2); gx++) for (let gy = Math.ceil((y0 + Math.min(0, y1, y2)) / G); gy * G <= y0 + Math.max(0, y1, y2); gy++) { const x = gx * G - x0, y = gy * G - y0, u = (x * y2 - x2 * y) / det, v = (x1 * y - x * y1) / det; if (u < 0 || v < 0 || u + v > 1) continue; const z = P[a * 3 + 2] * (1 - u - v) + P[b * 3 + 2] * u + P[d * 3 + 2] * v, k = gx * 4096 + gy; if (!(m.get(k)! <= z)) m.set(k, z); }
  } } return m;
}
let clock = 0, count = 0; const frame = (dt: number, probe = false): Frame => ({ dt, realDt: dt, time: clock += dt, frame: ++count, probe });
/** deterministic random numbers */
const rng = (seed: number) => () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
/** &seed=1,2,3 plays other sequences of interruptions (continuity). Worth a try after every change to blending or feet: rare poses make rare jumps */
const SEEDS = (new URLSearchParams(location.search).get('seed') ?? '11,3').split(',').map(Number);
const RATES: [string, () => (() => number)][] = [['20 fps', () => () => 1 / 20], ['60 fps', () => () => 1 / 60], ['144 fps', () => () => 1 / 144], ['uneven', () => { const r = rng(7); return () => .002 + r() * r() * .09; }]];
const names = (c: Character) => [...c.clips.keys()];
const F = (x: number, d = 3) => Number.isFinite(x) ? x.toFixed(d) : String(x);

/* ------------------------------------------------------------------ checks */
type Check = () => Promise<Result[]>;
const CHECKS: Record<string, Check> = {
  /** every event of every clip exactly once, in order, at its time, at any frame rate */
  async events() {
    const out: Result[] = [];
    for (const id of IDS) for (const [rate, step] of RATES) {
      const c = await make(id); let bad = '', total = 0, late = 0; const got: { n: string; t: number; at: number }[] = []; c.animator.onEvent((e, n) => { const k = c.clips.get(n)?.events.indexOf(e) ?? -1; if (n === c.animator.clip && k >= 0) got.push({ n: e.n, t: e.t, at: c.animator.clipTime }); }); // steps of the foot layer are not clip events
      for (const n of names(c)) for (const speed of [1, .6]) {
        const m = c.clips.get(n)!; const dt = step(), loops = m.loop ? 3 : 1; got.length = 0; c.animator.play(n, { restart: true, fade: .1, speed }); let t = 0; const end = (m.duration * loops - (m.loop ? .001 : 0)) / speed;
        while (t < end) { const h = Math.min(dt(), end - t); c.update(frame(h)); t += h; } if (!m.loop) c.update(frame(.1));
        const want: string[] = []; for (let k = 0; k < loops; k++) for (const e of m.events) want.push(e.n); total += want.length;
        if (got.map(g => g.n).join() !== want.join()) bad ||= `${n}: got ${got.map(g => g.n).join()} instead of ${want.join()}`;
        for (const g of got) late = Math.max(late, Math.abs(g.at - g.t));
      }
      out.push({ name: `events ${id} ${rate}`, ok: !bad && late < 1e-5, info: bad || `${total} events in order, clock at the callback off by at most ${late.toExponential(1)} s` });
    }
    return out;
  },
  /** weapon() and worldPos() are what hits are decided with: they must be the weapon and the bones that are on the screen */
  async weapon() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id), seg = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, P = new THREE.Vector3(), Q = new THREE.Vector3(), word = id === 'knight' ? 'Sword' : 'Mace', B = c.root.getObjectByName(word + '_base'), E = c.root.getObjectByName(word + '_tip'), bones = Object.values(c.bones); let apart = 0, off = 0, where = '', len = 0;
      if (!B || !E) { out.push({ name: `weapon ${id}`, ok: false, info: `the model has no ${word}_base / ${word}_tip` }); continue; }
      for (const n of names(c)) {
        c.animator.play(n, { restart: true, fade: .1 }); const k = Math.ceil(c.clips.get(n)!.duration * 30);
        for (let i = 0; i < k; i++) {
          c.root.position.x += .02; c.root.rotation.y += .03; if (i === 20) c.animator.flinch(P.set(0, 0, -1), 1); c.lookAt(P.set(3, 1, 4)); c.update(frame(1 / 30)); c.weapon(seg);
          const d = Math.max(B.getWorldPosition(P).distanceTo(seg.base), E.getWorldPosition(P).distanceTo(seg.tip)); if (d > apart) { apart = d; where = `${n} ${F(c.animator.clipTime, 2)}`; } len = seg.base.distanceTo(seg.tip);
          for (const b of bones) off = Math.max(off, c.worldPos(b.name, P).distanceTo(Q.setFromMatrixPosition(b.matrixWorld)));
        }
      }
      out.push({ name: `weapon ${id}`, ok: apart < 5e-4 && off < 5e-4, info: `weapon() is ${F(apart * 1000)} mm from the ${word} on screen (${where}), worldPos() ${F(off * 1000)} mm from the bones, in ${names(c).length} clips. Length ${F(len, 2)} m` });
    }
    return out;
  },
  /** The body moves, the iron lies. While a clip has the weapon on the floor, neither breath nor looks nor blows move it, nothing pushes it deeper than a blow of the clips goes, and a fist on the haft stays on it. Also for a second after each clip, on the way back to the guard */
  async iron() {
    const out: Result[] = [];
    for (const id of IDS) for (const blows of [0, 1]) {
      const c = await make(id), r = c.rig, a = c.animator, w = c.arms, H = w.hull, kn = r.need('middle_01_l') * 3, b = w.bone * 3, q = w.bone * 4, S = c.scale, V = new Float64Array(3), P = new Float64Array(3), keepQ = r.q.slice(), keepP = r.p.slice(), at = new THREE.Vector3();
      const see = () => { r.point(w.bone, w.tip, 0, V, 0); const tip = [V[0], V[1], V[2]]; let low = Infinity; for (let i = 0; i < H.length; i += 3) { P[0] = H[i]; P[1] = H[i + 1]; P[2] = H[i + 2]; r.point(w.bone, P, 0, V, 0); low = Math.min(low, V[1]); } for (let i = 0; i < 3; i++) P[i] = r.mp[kn + i] - r.mp[b + i]; vRotInv(V, 0, r.mq, q, P, 0); return { tip, low, fist: [V[0], V[1], V[2]] }; };
      const clip = () => { keepQ.set(r.q); keepP.set(r.p); r.q.set(a.q); r.p.set(a.p); r.fk(); const s = see(); r.q.set(keepQ); r.p.set(keepP); r.fk(); return s; }, far = (x: number[], y: number[]) => Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]);
      const moved: number[] = [], slip: number[] = []; let where = '', slipAt = '', most = 0, slipMost = 0, sunk = 0, sunkAt = '', deep = 0, deepAt = '', rest = 0, last = new THREE.Vector3(); const seg = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, event = (n: string) => c.clips.get('mace_light')?.events.find(e => e.n === n)?.t ?? 9, from = event('impact'), to = event('drag_on');
      const run = (what: string, n: number, x: number, z: number) => { for (let i = 0; i < n; i++) {
        const yaw = c.root.rotation.y, cs = Math.cos(yaw), sn = Math.sin(yaw); if (a.clip) c.root.position.add(c.rootMotion); else { c.root.position.x += (z * sn - x * cs) / 60; c.root.position.z += (z * cs + x * sn) / 60; } a.setLocomotion(a.clip ? 0 : x, a.clip ? 0 : z);
        if (blows && i % 37 === 11) a.flinch(at.set(Math.sin(i), 0, Math.cos(i)), .5 + .5 * (i % 2)); c.lookAt(at.set(c.root.position.x + Math.sin(i * .02) * 3 * S, .9 * S, c.root.position.z + 3 * S), 1); c.update(frame(1 / 60));
        const p = clip(), s = see(), when = `${what} ${F(a.clip ? a.clipTime : i / 60, 2)}`; const deeper = Math.min(p.low, .08) - s.low; if (deeper > sunk) { sunk = deeper; sunkAt = when; } if (-s.low > deep) { deep = -s.low; deepAt = when; }
        if (p.low < .05) { const d = far(p.tip, s.tip); moved.push(d); if (d > most) { most = d; where = when; } } if (Math.hypot(p.fist[0], p.fist[2]) < .05) { const d = far(p.fist, s.fist); slip.push(d); if (d > slipMost) { slipMost = d; slipAt = when; } }
        c.weapon(seg); if (what === 'mace_light' && a.clipTime > from && a.clipTime <= to && seg.tip.distanceTo(last) * 60 < .45) rest += 1 / 60; last.copy(seg.tip);
      } };
      for (const [what, x, z] of id === 'knight' ? [['standing', 0, 0], ['running', 0, 4.6], ['circling', 3, 0]] as const : [['standing', 0, 0], ['walking', 0, 2.3], ['approaching', 0, 3.4], ['circling', 1.15, 0]] as const) { c.reset(); run(what, 260, x, z); }
      for (const name of names(c)) { if (/^t_|walk|run_|strafe|turn|idle/.test(name) || (blows && /kneel|rise/.test(name))) continue; c.reset(); // nobody can hit him before he has risen
        a.play(name === 'rise' ? 'kneel' : 'idle', { fade: 0 }); for (let i = 0; i < 20; i++) c.update(frame(1 / 60)); a.play(name, { restart: true, fade: name === 'kneel' ? 0 : id === 'knight' ? .11 : .28 }); run(name, Math.round(Math.min(5, c.clips.get(name)!.duration) * 60), 0, 0); if (name !== 'death') { a.toLocomotion(.35); run(`after ${name}`, 60, 0, 0); } }
      const cm = (x: number) => F(x * 100, 2), ninety = (x: number[]) => x.sort((a, b) => a - b)[Math.floor(.9 * (x.length - 1))] ?? 0;
      out.push({ name: `${id}: what lies on the floor stays there${blows ? ', with a blow every .6 s' : ''}`, ok: moved.length > 100 && ninety(moved) < .002 && most < .03 && ninety(slip) < (blows ? .03 : .01) && (blows > 0 || sunk < .01) && deep < .075 && (id === 'knight' || rest > .2), info: `${moved.length} pictures with the weapon on the floor: its head is ${cm(ninety(moved))} cm or less from where the clip has it in 90 % of them, at most ${cm(most)} cm (${where}). Never more than ${cm(sunk)} cm deeper than the clip${sunk > .001 ? ` (${sunkAt})` : ''}, never deeper than ${cm(deep)} cm${deep > .001 ? ` (${deepAt})` : ''}. ${slip.length ? `Left fist on the haft in ${slip.length} pictures, slips ${cm(ninety(slip))} cm or less in 90 %, at most ${cm(slipMost)} cm (${slipAt}). ` : ''}${id === 'oswald' ? `After the first blow of mace_light the mace rests for ${F(rest, 2)} s` : ''}` });
    }
    return out;
  },
  /** the same input after reset() gives the same body, digit by digit: also in retro style and in frames that nobody sees */
  async repeat() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id), clips = names(c).filter(n => !/^t_/.test(n) && !c.clips.get(n)!.loop), seg = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, P = new THREE.Vector3(); let log: number[] = []; c.animator.onEvent(e => { log.push(e.n.length, e.t); });
      const fight = (blind: (i: number) => boolean) => {
        const r = rng(99), o: number[] = log = []; c.root.position.set(1, 0, -2); c.root.rotation.y = .4; c.animator.timeScale = 1; c.reset();
        for (let i = 0; i < 700; i++) {
          if (i % 37 === 5) c.animator.play(clips[Math.floor(r() * clips.length)], { restart: true, fade: r() * .2, speed: .7 + r() * .6 }); if (i % 37 === 30) c.animator.toLocomotion(.2); if (i % 90 === 60 && c.clips.has('block')) c.animator.play('block', { layer: 'upper' }); if (i % 90 === 85) c.animator.stopUpper(.2);
          if (i % 23 === 0) { c.animator.setLocomotion((r() - .5) * 4, (r() - .3) * 5); c.animator.timeScale = r() < .15 ? .3 : 1; } if (i % 51 === 7) c.animator.flinch(P.set(r() - .5, 0, r() - .5).normalize(), .5 + r()); c.lookAt(i % 200 < 150 ? P.set(4 * Math.sin(i * .02), 1.4, 3) : null);
          const dt = i % 29 < 2 ? 0 : .004 + r() * .03, f = frame(dt); f.blind = blind(i); c.root.position.add(c.rootMotion); c.root.rotation.y += (r() - .5) * .1; c.update(f);
          c.weapon(seg); o.push(...seg.base.toArray(), ...seg.tip.toArray(), ...c.worldPos('head', P).toArray(), ...c.worldPos('spine_03', P).toArray(), ...c.rootMotion.toArray(), c.animator.clipTime);
        }
        return o;
      };
      const never = () => false, a = fight(never), apart = (b: number[]) => a.length !== b.length ? Infinity : a.reduce((m, x, i) => Math.max(m, Math.abs(x - b[i])), 0);
      c.setStyle('retro'); const retro = apart(fight(never)); c.setStyle('souls'); const again = apart(fight(never)), blind = apart(fight(() => true)), mixed = apart(fight(i => i % 100 < 50)); let bad = 0; for (const x of c.attachments) for (const v of x.p) if (!Number.isFinite(v)) bad++;
      out.push({ name: `repeat ${id}`, ok: !retro && !again && !blind && !mixed && !bad && a.every(Number.isFinite), info: `${a.length} numbers of a 12 s fight. Largest difference: again ${again}, retro ${retro}, blind ${blind}, blind now and then ${mixed}${bad ? `, ${bad} BAD NUMBERS in the cloth` : ''}` });
    }
    return out;
  },
  /** Whoever hears of an event asks where a foot or the weapon is, and gets the pose of that moment. Asking must not change anything: the body goes on exactly as if nobody had asked. Turning on the spot matters most: then the foot layer announces steps of its own */
  async asking() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id), clips = names(c).filter(n => !/^t_/.test(n) && !c.clips.get(n)!.loop), seg = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, P = new THREE.Vector3(), B = c.rig.mp; let ask = false, asked = 0, own = 0, off = 0, live = true;
      c.animator.onEvent((e, clip) => { if (!ask || !live) return; asked++; const step = e.n === 'step_l' ? 'foot_l' : e.n === 'step_r' ? 'foot_r' : null; if (step && clip === 'idle') own++; c.weapon(seg); if (step) off = Math.max(off, c.worldPos(step, P).y - c.root.position.y); });
      const fight = (listen: boolean) => {
        const r = rng(7), o: number[] = []; ask = listen; asked = own = 0; c.root.position.set(1, 0, -2); c.root.rotation.y = .4; c.reset(); let turn = 0;
        for (let i = 0; i < 1500; i++) {
          if (i % 97 === 5) { c.animator.setLocomotion(0, 0); turn = (r() < .5 ? -1 : 1) * (.8 + 2 * r()); } if (i % 97 === 70) { turn = 0; if (r() < .6) c.animator.setLocomotion((r() - .5) * 4, (r() - .3) * 5); else c.animator.play(clips[Math.floor(r() * clips.length)], { restart: true, fade: .12 }); }
          if (i % 97 === 92) c.animator.toLocomotion(.2); if (i % 61 === 7) c.animator.flinch(P.set(r() - .5, 0, r() - .5).normalize(), .7);
          c.root.position.add(c.rootMotion); c.root.rotation.y += turn / 60; c.update(frame(1 / 60)); for (let k = 0; k < B.length; k++) o.push(B[k]);
        }
        return o;
      };
      const a = fight(false), b = fight(true), n = B.length; live = false; let most = 0, at = 0, bad = 0; for (let i = 0; i < a.length; i += n) { let d = 0; for (let k = 0; k < n; k++) d = Math.max(d, Math.abs(a[i + k] - b[i + k])); if (d > 1e-9) bad++; if (d > most) { most = d; at = i / n; } }
      out.push({ name: `asking changes nothing, ${id}`, ok: most < 1e-9 && own > 10 && a.length === b.length, info: `25 s twice, the second time with a listener that asks for the weapon and the foot at each of ${asked} events, ${own} of them steps of the foot layer while turning on the spot. ${bad} of ${a.length / n} pictures differ, a joint by at most ${F(most * 1000, most ? 1 : 0)} mm${most ? ` (picture ${at})` : ''}` });
    }
    return out;
  },
  /** Not a check of the runtime but of the animation files: what would look wrong however well they are played. Only runs when asked for by name */
  async clips() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id), r = c.rig, m = r.mp, B = (n: string) => r.need(n), lines: string[] = [];
      const floor: [string, number, number][] = [['ball_l', -.02, 1], ['ball_r', -.02, 1], ['calf_l', .02, 1], ['calf_r', .02, 1], ['hand_l', 0, 1], ['hand_r', 0, 1], ['pelvis', .06, 1], ['head', .05, 1]].map(([n, y]) => [n as string, y as number, B(n as string)]);
      const face = id === 'knight' ? helmet(c) : [];
      for (const [n, k] of c.clips) {
        if (n.startsWith('t_')) continue; const say: string[] = [], last = new Float64Array(m.length), low = new Map<string, number>(); let fast = 0, who = '', when = 0, jerky = 0; c.reset(); c.animator.play(n, { restart: true, fade: 0 }); c.update(frame(0, true)); last.set(m); const N = Math.floor(k.duration * 120), at = (name: string) => k.events.find(e => e.n === name)?.t ?? -1;
        for (let i = 1; i < N; i++) {
          c.update(frame(1 / 120, true)); for (let j = 0; j < r.n; j++) { const v = Math.hypot(m[j * 3] - last[j * 3], m[j * 3 + 1] - last[j * 3 + 1], m[j * 3 + 2] - last[j * 3 + 2]) * 120; if (v > fast) { fast = v; who = r.names[j]; when = c.animator.clipTime; } if (r.names[j] === 'pelvis' && v > 9) jerky = c.animator.clipTime; } last.set(m);
          for (const [b, y, j] of floor) if (m[j * 3 + 1] < y) low.set(b, Math.min(low.get(b) ?? 9, m[j * 3 + 1]));
          if (Math.abs(c.animator.clipTime - at('drink')) < .004) { // the flask hangs on weapon_r, its mouth 82 mm up the handle, its belly 100 mm down
            const h = B('head'), w = B('weapon_r'), V = new Float64Array(9); V[1] = .082; V[4] = -.1; r.point(w, V, 0, V, 6); r.point(w, V, 3, V, 3); const tip = V[4] - V[7]; for (let a = 0; a < 3; a++) V[a] = V[6 + a] - m[h * 3 + a]; vRotInv(V, 0, r.mq, h * 4, V, 0);
            let d = 9; for (let i = 0; i < face.length; i += 3) d = Math.min(d, Math.hypot(face[i] - V[0], face[i + 1] - V[1], face[i + 2] - V[2])); if (d > .06) say.push(`at the event "drink" the mouth of the flask is ${F(d * 100, 0)} cm from the helmet`); if (tip < .02) say.push(`at the event "drink" the flask is not tipped: its belly is ${F(tip * 100, 0)} cm above its mouth`);
          }
        }
        if (fast > 45) say.push(`${who} moves at ${F(fast, 0)} m/s at ${F(when, 2)} s (a fast sword hand has 15 to 25): two keys that do not belong together?`); if (jerky) say.push(`the hips jump at ${F(jerky, 2)} s`);
        for (const [b, y] of low) say.push(`${b} is ${b.startsWith('ball') ? '' : 'down to '}${F(y * 100, 0)} cm ${b.startsWith('ball') ? 'under' : 'over'} the floor`.replace(/(-?)(\d+) cm (under|over)/, (_, s, d) => `${d} cm ${s ? 'under' : 'over'}`));
        if (k.seam > 3) say.push(`last and first frame are ${F(k.seam, 1)} degrees apart (a loop needs the first pose again as its last key)`);
        const g = k.gait; if (g) { if (g.measured > 0 && g.claimed > 0 && Math.abs(g.measured / g.claimed - 1) > .12) say.push(`the feet go ${F(g.measured, 2)} m/s, the library says ${F(g.claimed, 2)}`); if (g.measured <= 0) say.push('no steady ground speed: the planted feet slide'); if (g.resynced) say.push(`step events are not where the feet land (${[...g.marks].map(t => F(t, 2)).join(', ')})`); }
        if (say.length) lines.push(`${n.padEnd(12)} ${say.join('; ')}`);
      }
      out.push({ name: `clips ${id}`, ok: !lines.length, info: lines.length ? lines.join('\n     ') : `${c.clips.size - 4} clips, nothing to complain about` });
    }
    return out;
  },
  /** gameplay runs its own clock next to ours */
  async cliptime() {
    const c = await make('knight'); let worst = 0; const r = rng(3);
    for (const n of names(c)) { const m = c.clips.get(n)!; if (m.loop) continue; c.animator.timeScale = .5 + r(); const sp = .5 + r(); c.animator.play(n, { restart: true, speed: sp }); let t = 0; while (t < m.duration) { const h = r() * .05; c.update(frame(h)); t = Math.min(m.duration, t + h * c.animator.timeScale * sp); worst = Math.max(worst, Math.abs(t - c.animator.clipTime)); } if (!c.animator.clipDone) worst = 9; }
    return [{ name: 'clipTime = sum of dt * timeScale * speed', ok: worst < 1e-9, info: `largest difference ${worst.toExponential(1)} s` }];
  },
  /** the distance a clip carries the body must not depend on the frame rate, also while clips fade into each other or are interrupted */
  async rootmotion() {
    const out: Result[] = [];
    const script: [number, (c: Character) => void][] = [[0, c => c.animator.play('t_lunge', { restart: true, fade: .12 })], [.45, c => c.animator.play('t_turn', { restart: true, fade: .15 })], [.9, c => c.animator.play('t_loop', { restart: true, fade: .2 })], [2.31, c => c.animator.play('t_loop', { restart: true, fade: .1 })], [3.3, c => c.animator.play('t_lunge', { restart: true, fade: .08 })], [3.72, c => c.animator.toLocomotion(.3)]];
    const run = async (id: Id, step: () => number) => {
      const c = await make(id); let x = 0, z = 0, yaw = 0, t = 0, k = 0; const root = c.rig.need('root'); let drift = 0;
      while (t < 4.5) {
        while (k < script.length && t >= script[k][0] - 1e-9) script[k++][1](c);
        const next = Math.min(4.5, k < script.length ? script[k][0] : 9), h = Math.min(step(), next - t); c.root.rotation.y = 0; c.update(frame(h)); const cs = Math.cos(yaw), sn = Math.sin(yaw);
        x += c.rootMotion.x * cs + c.rootMotion.z * sn; z += c.rootMotion.z * cs - c.rootMotion.x * sn; yaw += c.rootYaw; t += h; drift = Math.max(drift, Math.hypot(c.rig.p[root * 3] - c.rig.restP[root * 3], c.rig.p[root * 3 + 2] - c.rig.restP[root * 3 + 2]));
      }
      return { x, z, yaw, drift };
    };
    for (const id of IDS) {
      const s = id === 'oswald' ? CFG.bossScale : 1, ref = await run(id, () => 1 / 480); let worst = 0, turn = 0, drift = 0;
      for (const [, step] of RATES) { const r = await run(id, step()); worst = Math.max(worst, Math.hypot(r.x - ref.x, r.z - ref.z)); turn = Math.max(turn, Math.abs(r.yaw - ref.yaw)); drift = Math.max(drift, r.drift); }
      out.push({ name: `root motion ${id}, four frame rates, with crossfades`, ok: worst < .01 * s && turn < .01, info: `total ${F(ref.x)}, ${F(ref.z)} m, ${F(ref.yaw * DEG, 1)} deg. Largest difference ${F(worst * 1000, 2)} mm, ${F(turn * DEG, 3)} deg. Root bone left in the pose: ${F(drift * 1000, 3)} mm` });
      const c = await make(id); let z = 0; c.animator.play('t_lunge', { restart: true, fade: 0 }); c.rootMotionScale = .5; for (let i = 0; i < 80; i++) { c.update(frame(1 / 60)); z += c.rootMotion.z; } const half = z; z = 0; c.rootMotionScale = 1; c.root.rotation.y = Math.PI / 2; c.animator.play('t_lunge', { restart: true, fade: 0 }); let x = 0; for (let i = 0; i < 80; i++) { c.update(frame(1 / 60)); x += c.rootMotion.x; }
      out.push({ name: `rootMotionScale and heading ${id}`, ok: Math.abs(half - .6 * s) < .002 * s && Math.abs(x - 1.2 * s) < .002 * s, info: `half scale ${F(half)} m of ${F(1.2 * s)}, facing +X ${F(x)} m along X` });
      let l = 0; c.root.rotation.y = 0; c.animator.play('t_loop', { restart: true, fade: 0 }); for (let i = 0; i < 7 * 20; i++) { c.update(frame(1 / 20)); l += c.rootMotion.z; } out.push({ name: `looping root motion ${id}`, ok: Math.abs(l - 9.8 * s) < .003 * s, info: `${F(l)} m after ten loops, expected ${F(9.8 * s)}` });
      c.animator.play('t_spin', { restart: true, fade: 0 }); let y = 0; z = 0; for (let i = 0; i < 70; i++) { c.update(frame(1 / 60)); y += c.rootYaw; z += c.rootMotion.z; } out.push({ name: `a full turn stays in the pose ${id}`, ok: Math.abs(y) < 1e-9 && Math.abs(z - .5 * s) < .002 * s, info: `rootYaw ${F(y * DEG)} deg, travelled ${F(z)} m` });
    }
    return out;
  },
  /**
   * During a fade from A to B every bone must lie on the shortest arc between pure A and pure B. The bind pose, or a dip to a third pose, would not.
   * Only when the clips have turned a joint more than half a circle apart since the fade began, it has to be on the other half of that same circle.
   */
  async bindpose() {
    const out: Result[] = [];
    for (const id of IDS) {
      const [x, a, b] = [await make(id), await make(id), await make(id)], L = names(x).filter(n => !n.startsWith('t_')), W = new Float64Array(12); let worst = 0, where = '', pairs = 0; const round = new Set<string>();
      for (const A of [null, ...L]) for (const B of [null, ...L]) {
        if (A === null && B === null) continue; const at = A ? x.clips.get(A)!.duration * .4 : 0; pairs++;
        for (const c of [x, a, b]) c.reset();
        const start = (c: Character, n: string | null, o: { fade: number; startAt?: number; speed?: number }) => n ? c.animator.play(n, { restart: true, ...o }) : c.animator.toLocomotion(o.fade);
        for (const c of [x, a]) start(c, A, { fade: 0, startAt: at }); start(b, B, { fade: 0 }); start(x, B, { fade: .2 });
        for (let i = 0; i < 24; i++) {
          for (const c of [x, a, b]) c.animator.advance(1 / 60); const under = x.animator.mix().full; if (A && under.length > 1) start(a, A, { fade: 0, startAt: under[0].t, speed: 0 }); // a clip that is broken off runs down
          for (const c of [x, a, b]) c.animator.sample();
          for (let j = 0; j < x.rig.n; j++) { const q = x.animator.q, qa = a.animator.q, qb = b.animator.q, ab = qAngle(qa, j * 4, qb, j * 4), xa = qAngle(q, j * 4, qa, j * 4), xb = qAngle(q, j * 4, qb, j * 4), v = (x.animator as unknown as { full: { top: { known: boolean; rel: Float64Array } } }).full.top, far = v.known && v.rel[j * 4 + 3] < 0; if (far) round.add(A + '>' + B);
            const e = far ? Math.min(Math.abs(2 * Math.PI - xa - xb - ab), Math.abs(Math.abs(xa - xb) - ab)) : xa + xb - ab; if (e > worst) { worst = e; where = `${A} > ${B} ${x.rig.names[j]} frame ${i}: ${F(xa * DEG, 1)} + ${F(xb * DEG, 1)} against ${F(ab * DEG, 1)}`; } }
        }
      }
      void W; out.push({ name: `no bind pose in ${pairs} transitions, ${id}`, ok: worst < .5 / DEG, info: `largest detour ${F(worst * DEG, 3)} deg (${where}). In ${round.size} transitions a joint goes the longer way round, because the clips part by more than half a circle on the way` });
    }
    return out;
  },
  /** Every clip broken off by every other one, at three moments, with the shortest fade of the game (50 ms). Nobody may be snapped into the other pose: hands and head stay in the range of what the clips themselves do */
  async haste() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id), r = c.rig, L = names(c).filter(n => !n.startsWith('t_')), B = ['hand_r', 'hand_l', 'head'].map(n => r.need(n) * 3), last = new Float64Array(9), own = [0, 0, 0], top = [0, 0, 0], where = ['', '', '']; let cuts = 0;
      const put = () => { for (let b = 0; b < 3; b++) for (let k = 0; k < 3; k++) last[b * 3 + k] = r.mp[B[b] + k]; }, dt = 1 / 120;
      const look = (best: number[], say: string | null) => { for (let b = 0; b < 3; b++) { const v = Math.hypot(r.mp[B[b]] - last[b * 3], r.mp[B[b] + 1] - last[b * 3 + 1], r.mp[B[b] + 2] - last[b * 3 + 2]) / dt; if (v > best[b]) { best[b] = v; if (say) where[b] = say; } } put(); };
      for (const n of L) { c.reset(); c.animator.play(n, { fade: 0, restart: true }); c.update(frame(0, true)); put(); for (let i = 1; i < c.clips.get(n)!.duration / dt; i++) { c.update(frame(dt, true)); look(own, null); } }
      for (const A of L) for (const share of [.2, .35, .6]) for (const n of L) { const t = c.clips.get(A)!.duration * share; c.reset(); c.animator.play(A, { fade: 0, restart: true, startAt: t }); c.update(frame(dt, true)); put(); c.animator.play(n, { fade: .05, restart: true }); cuts++; for (let i = 0; i < 26; i++) { c.update(frame(dt, true)); look(top, `${A} at ${F(t, 2)} > ${n}`); } }
      const most = Math.max(...own); out.push({ name: `nobody is snapped into another clip, ${id}`, ok: Math.max(...top) < 1.8 * most, info: `${cuts} interruptions with a fade of 50 ms. ${['right hand', 'left hand', 'head'].map((w, b) => `${w} at most ${F(top[b], 1)} m/s (${where[b]}), in the clips ${F(own[b], 1)}`).join('; ')}. Human scale` });
    }
    return out;
  },
  /** The same for the legs, over the ground: every action of the game out of every gait, at ten moments of the stride, with the fades of the game. The upper body may be there at once, the feet have to walk there */
  async legs() {
    const out: Result[] = []; for (const id of IDS) {
      const c = await make(id), dt = 1 / 120, r = c.rig, S = c.scale, a = c.animator, B = ['foot_l', 'foot_r', 'calf_l', 'calf_r'].map(n => r.need(n) * 3), last = new Float64Array(12), now = new Float64Array(12), own = [0, 0], thrown = /hit_heavy|death/;
      const gaits = (id === 'knight' ? [['run', 0, 4.6], ['ahead', 0, 3.4], ['right', 3, 0], ['left', -3, 0], ['back', 0, -2.6]] : [['walk', 0, 2.3], ['ahead', 0, 3.4], ['right', 1.15, 0], ['back', 0, -.7]]) as [string, number, number][];
      const acts = (id === 'knight' ? [['parry', .05], ['light_1', .11], ['heavy_1', .11], ['hit_light', .05], ['guard_break', .05], ['hit_heavy', .05], ['death', .1]] : [['mace_light', .28], ['mace_heavy', .28], ['circlet', .28], ['roar', .35], ['stagger', .18], ['death', .15]]) as [string, number][];
      const put = (o: Float64Array) => { const cs = Math.cos(c.root.rotation.y), sn = Math.sin(c.root.rotation.y), p = c.root.position; for (let k = 0; k < 4; k++) { const x = r.mp[B[k]], z = r.mp[B[k] + 2]; o[k * 3] = p.x / S + x * cs + z * sn; o[k * 3 + 1] = r.mp[B[k] + 1]; o[k * 3 + 2] = p.z / S + z * cs - x * sn; } };
      const go = (x: number, z: number) => { const cs = Math.cos(c.root.rotation.y), sn = Math.sin(c.root.rotation.y); if (a.clip) c.root.position.add(c.rootMotion); c.root.position.x += (z * sn - x * cs) * dt; c.root.position.z += (z * cs + x * sn) * dt; const f = frame(dt); f.blind = true; c.update(f); };
      const look = (best: number[], say: (b: number) => void) => { put(now); for (let k = 0; k < 4; k++) { const v = Math.hypot(now[k * 3] - last[k * 3], now[k * 3 + 1] - last[k * 3 + 1], now[k * 3 + 2] - last[k * 3 + 2]) / dt; if (v > best[k >> 1]) { best[k >> 1] = v; say(k >> 1); } } last.set(now); };
      const start = (x: number, z: number, n: number) => { c.root.position.set(0, 0, 0); c.root.rotation.y = 0; c.reset(); for (let i = 0; i < n; i++) { a.setLocomotion(x, z); go(x, z); } put(last); };
      for (const [, x, z] of gaits) { start(x, z, 240); for (let i = 0; i < 160; i++) { go(x, z); look(own, () => {}); } }
      const top = [[0, 0], [0, 0]], where = [['', ''], ['', '']]; let n = 0;
      for (const [g, x, z] of gaits) for (const [act, fade] of acts) for (let ph = 0; ph < 10; ph++) { start(x, z, 200 + ph * 9); a.play(act, { fade, restart: true }); n++; const w = thrown.test(act) ? 1 : 0; let vx = x, vz = z; for (let i = 0; i < 45; i++) { vx *= .905; vz *= .905; a.setLocomotion(0, 0); go(vx, vz); look(top[w], b => { where[w][b] = `${g} > ${act}`; }); } }
      out.push({ name: `nobody's legs are snapped into another clip, ${id}`, ok: Math.max(...top[0]) < 1.4 * Math.max(...own) && Math.max(...top[1]) < 2 * Math.max(...own), info: `${n} actions started out of a gait. Fastest foot ${F(top[0][0], 1)} m/s (${where[0][0]}), knee ${F(top[0][1], 1)} (${where[0][1]}), in the gaits ${F(own[0], 1)} and ${F(own[1], 1)}. Thrown through the air (${acts.filter(q => thrown.test(q[0])).map(q => q[0]).join(', ')}): foot ${F(top[1][0], 1)} (${where[1][0]}), knee ${F(top[1][1], 1)}. Human scale` });
    }
    return out;
  },
  /** Every change of direction the fight knows, at six moments of the stride and with the acceleration of the game. Nobody's foot may be flung about: that happens when the gaits shoot through standing still */
  async turns() {
    const out: Result[] = [], P = CFG.player, d = Math.SQRT1_2, dt = 1 / 60; type Go = [string, number, number];
    const ring = (ahead: number, side: number, back: number): Go[] => [['stand', 0, 0], ...([['ahead', 0, 1], ['ahead right', d, d], ['right', 1, 0], ['back right', d, -d], ['back', 0, -1], ['back left', -d, -d], ['left', -1, 0], ['ahead left', -d, d]] as Go[]).map(([n, x, z]): Go => { const v = 1 / Math.hypot(x / side, z / (z > 0 ? ahead : back)); return [n, x * v, z * v]; })];
    const sets: Record<Id, [string, Go[]][]> = { knight: [['locked on', ring(P.lockForward, P.lockStrafe, P.lockBack)], ['behind the shield', ring(P.blockSpeed, P.blockSpeed, P.blockSpeed)], ['free', [['stand', 0, 0], ['walk', 0, 1.6], ['run', 0, P.runSpeed]]]],
      oswald: [['', [['stand', 0, 0], ['walk', 0, CFG.boss.walkSpeed], ['approach', 0, CFG.boss.approachSpeed], ['right', 1.15, 0], ['left', -1.15, 0], ['ahead right', 1.15, .9], ['ahead left', -1.15, .9], ['back right', 1.15, -.7], ['back left', -1.15, -.7], ['back', 0, -.7]]]] };
    for (const id of IDS) {
      const c = await make(id), r = c.rig, acc = id === 'knight' ? P.accel : CFG.boss.accel, B = ['foot_l', 'foot_r', 'hand_l', 'hand_r'].map(n => r.need(n) * 3), last = new Float64Array(12), now = new Float64Array(12), top = new Float64Array(2); let vx = 0, vz = 0, tx = 0, tz = 0;
      const begin = (x: number, z: number) => { c.reset(); c.root.position.set(0, 0, 0); vx = tx = x; vz = tz = z; };
      const step = (look: boolean) => {
        const ex = tx - vx, ez = tz - vz, l = Math.hypot(ex, ez), m = acc * dt; if (l > m) { vx += ex / l * m; vz += ez / l * m; } else { vx = tx; vz = tz; } c.root.position.x -= vx * dt; c.root.position.z += vz * dt; c.animator.setLocomotion(vx, vz); c.update({ ...frame(dt), blind: true });
        for (let b = 0; b < 4; b++) { now[b * 3] = r.mp[B[b]] + c.root.position.x / c.scale; now[b * 3 + 1] = r.mp[B[b] + 1]; now[b * 3 + 2] = r.mp[B[b] + 2] + c.root.position.z / c.scale; if (look) top[b >> 1] = Math.max(top[b >> 1], Math.hypot(now[b * 3] - last[b * 3], now[b * 3 + 1] - last[b * 3 + 1], now[b * 3 + 2] - last[b * 3 + 2]) / dt); } last.set(now);
      };
      for (const [set, L] of sets[id]) {
        const own = L.map(([, x, z]) => { begin(x, z); top.fill(0); for (let i = 0; i < 160; i++) step(i > 60); return [...top]; }), feet: number[] = [], hands: number[] = []; let worst = 0, what = '';
        for (let a = 0; a < L.length; a++) for (let b = 0; b < L.length; b++) if (a !== b) {
          top.fill(0); for (let k = 0; k < 6; k++) { begin(L[a][1], L[a][2]); for (let i = 0; i < 48 + k * 9.5; i++) step(false); tx = L[b][1]; tz = L[b][2]; for (let i = 0; i < 42; i++) step(true); }
          const f = top[0] / Math.max(own[a][0], own[b][0]); feet.push(f); hands.push(top[1] / Math.max(own[a][1], own[b][1])); if (f > worst) { worst = f; what = `${L[a][0]} > ${L[b][0]}: ${F(top[0], 1)} m/s, ${F(top[0] / .6, 0)} cm in a picture`; }
        }
        const mid = (v: number[]) => F(v.sort((x, y) => x - y)[v.length >> 1], 2); out.push({ name: `nobody's feet are flung about when he turns round, ${id}${set && ' ' + set}`, ok: worst < 1.75 && Math.max(...hands) < 2, info: `${feet.length} changes of direction at 6 moments of the stride. Fastest foot against the fastest of both gaits: as a rule x${mid(feet)}, at most x${F(worst, 2)} (${what}). Hands x${mid(hands)}, at most x${F(Math.max(...hands), 2)}` });
      }
    }
    return out;
  },
  /** Random interruptions. If the motion is continuous, four times as many frames mean steps a quarter of the size; a jump would keep its size. */
  async continuity() {
    const out: Result[] = [];
    for (const id of IDS) for (const seed of SEEDS) {
      const run = async (rate: number) => {
        const c = await make(id), r = rng(seed), L = names(c).filter(n => !n.startsWith('t_')), last = new Float64Array(c.rig.n * 3), lastQ = new Float64Array(c.rig.n * 4); let step = 0, turn = 0, who = '', whoQ = '', nan = false, before = ''; const state = (c: Character) => JSON.stringify(c.body.footState(), (_, v) => typeof v === 'number' ? +v.toFixed(3) : v).replace(/"/g, '') + ' planted ' + Array.from(c.animator.planted).map(v => F(v, 2)) + ' stretch ' + F(c.animator.stretch, 3); let vx = 0, vz = 0, yaw = 0, first = true;
        for (let k = 0; k < 70; k++) {
          const roll = r(), pick = L[Math.floor(r() * L.length)], len = Math.round((.03 + r() * .5) * 60) / 60;
          if (roll < .45) c.animator.play(pick, { restart: true, fade: .08 + r() * .2 }); else if (roll < .7) { c.animator.toLocomotion(.2); vx = (r() - .5) * 4 * c.scale; vz = (r() - .4) * 5 * c.scale; } else if (roll < .85) c.animator.play(L[Math.floor(r() * L.length)], { layer: 'upper', restart: true, fade: .12 }); else c.animator.stopUpper(.15);
          yaw = (r() - .5) * 4; const look = new THREE.Vector3((r() - .5) * 8, 1.5, (r() - .5) * 8); c.lookAt(r() < .7 ? look : null);
          for (let i = 0; i < len * rate; i++) {
            const h = 1 / rate, w = !c.animator.clip; c.root.rotation.y += yaw * h; const s = Math.sin(c.root.rotation.y), q = Math.cos(c.root.rotation.y); if (w) { c.root.position.x += (vz * s - vx * q) * h; c.root.position.z += (vz * q + vx * s) * h; } c.animator.setLocomotion(w ? vx : 0, w ? vz : 0); c.update(frame(h));
            for (let j = 0; j < c.rig.n; j++) { const d = Math.hypot(c.rig.mp[j * 3] - last[j * 3], c.rig.mp[j * 3 + 1] - last[j * 3 + 1], c.rig.mp[j * 3 + 2] - last[j * 3 + 2]), a = qAngle(c.rig.q, j * 4, lastQ, j * 4); if (!first && d > step) { step = d; who = c.rig.names[j] + ' in ' + (c.animator.clip ?? 'locomotion') + ' at ' + F(c.animator.clipTime, 2) + ' ' + JSON.stringify(c.animator.mix().full, (_, v) => typeof v === 'number' ? +v.toFixed(3) : v) + ' from ' + Array.from(last.slice(j * 3, j * 3 + 3)).map(v => v.toFixed(3)) + ' to ' + Array.from(c.rig.mp.slice(j * 3, j * 3 + 3)).map(v => v.toFixed(3)); } if (!first && a > turn) { turn = a; whoQ = c.rig.names[j] + ' in ' + (c.animator.clip ?? 'locomotion') + ' at ' + F(c.animator.clipTime, 2) + ' ' + JSON.stringify(c.animator.mix().full, (_, v) => typeof v === 'number' ? +v.toFixed(3) : v) + ' last ' + Array.from(lastQ.slice(j * 4, j * 4 + 4)).map(v => v.toFixed(3)) + ' now ' + Array.from(c.rig.q.slice(j * 4, j * 4 + 4)).map(v => v.toFixed(3)) + ' clip pose ' + Array.from(c.animator.q.slice(j * 4, j * 4 + 4)).map(v => v.toFixed(3)) + '\n        before ' + before + '\n        after  ' + state(c); } if (!(d < 9)) nan = true; }
            last.set(c.rig.mp); lastQ.set(c.rig.q); first = false; before = state(c);
          }
        }
        return { step, turn, who, whoQ, nan };
      };
      const a = await run(120), b = await run(480);
      out.push({ name: `continuous under 70 random interruptions, sequence ${seed}, ${id}`, ok: !a.nan && !b.nan && b.step < .45 * a.step && b.turn < .45 * a.turn, info: `largest step of a joint ${F(a.step * 1000, 1)} mm at 120 Hz (${a.who}), ${F(b.step * 1000, 1)} mm at 480 Hz (${b.who}). Turn ${F(a.turn * DEG, 2)} deg (${a.whoQ}) and ${F(b.turn * DEG, 2)} deg (${b.whoQ})` });
    }
    return out;
  },
  /** Staggered in the middle of a full turn: the hips must keep going round one way, whatever moment it happens at */
  async spin() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id), H = c.rig.need('pelvis') * 4, n = id === 'knight' ? 'hit_heavy' : 'stagger', last = new Float64Array(4); let fast = 0, where = ''; const natural = 2 * Math.PI * 1.5 / 960; let far = 0;
      for (let t0 = .1; t0 < .9; t0 += .02) for (const lead of [0, .1]) {
        c.reset(); c.animator.play('t_spin', { restart: true, fade: 0 }); let first = true;
        for (let i = 0; i < 960; i++) { const t = i / 960; if (Math.abs(t - t0) < 1e-9 + .5 / 960) c.animator.play(n, { restart: true, fade: .3 }); if (lead && Math.abs(t - t0 - lead) < .5 / 960) c.animator.toLocomotion(.25); c.update(frame(1 / 960)); const a = qAngle(c.animator.q, H, last, 0); if (!first && a > fast) { fast = a; where = `${n} at ${F(t0, 2)} s, ${F(t - t0, 3)} s into the fade`; } far = Math.max(far, qAngle(c.animator.q, H, c.rig.restQ, H)); last.set(c.animator.q.subarray(H, H + 4)); first = false; }
      }
      out.push({ name: `interrupting a full turn never flips the hips, ${id}`, ok: fast < natural + 1.5 * 2 * Math.PI / .3 / 960 && far > 3, info: `fastest ${F(fast * DEG * 960, 0)} deg/s, ${where}. The turn itself has ${F(natural * DEG * 960, 0)}, unwinding a whole turn within the fade 1800 more; a flip would show as more than 100000` });
    }
    return out;
  },
  /** dt = 0 freezes the picture completely */
  async hitstop() {
    const out: Result[] = [];
    for (const style of ['souls', 'retro'] as const) {
      const c = await make('knight', true); c.setStyle(style); c.lookAt(new THREE.Vector3(1, 1.6, 4)); c.animator.play('light_1', { restart: true }); for (let i = 0; i < 20; i++) c.update(frame(1 / 60)); c.animator.flinch(new THREE.Vector3(1, 0, 0), 1); for (let i = 0; i < 3; i++) c.update(frame(1 / 60));
      const snap = () => { c.root.updateMatrixWorld(true); const o: number[] = []; for (const b of c.rig.nodes) o.push(...b.matrixWorld.elements); c.scene.parent!.traverse(m => { const g = (m as THREE.Mesh).geometry; if (/Cloth/.test(m.name) && g) o.push(...(g.attributes.position.array as Float32Array)); }); const s = c.weapon({ base: new THREE.Vector3(), tip: new THREE.Vector3() }); o.push(...s.base.toArray(), ...s.tip.toArray()); return o; };
      c.update(frame(0)); const a = snap(); let d = 0; for (let i = 0; i < 12; i++) { c.update(frame(0)); const b = snap(); for (let k = 0; k < a.length; k++) d = Math.max(d, Math.abs(a[k] - b[k])); }
      out.push({ name: `hit-stop holds the picture, ${style}`, ok: d === 0, info: `largest change of any of ${a.length} numbers over 12 frozen frames: ${d}` });
    }
    return out;
  },
  /** The console look may not change what gameplay sees. It shows about 14 poses a second, 40 while a weapon is live, 8 while he only stands, and the exact pose at once when showNow() is called */
  async retro() {
    const out: Result[] = [], P = new THREE.Vector3(), O = new THREE.Vector3(), s = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, t = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, pose = (c: Character) => ['spine_02', 'upperarm_r', 'thigh_l'].map(n => c.bones[n].quaternion.toArray().join()).join();
    for (const id of IDS) {
      const [a, b] = [await make(id), await make(id)], r = rng(5), L = names(a); b.setStyle('retro'); let d = 0, plays = 0, off = 0, near = 0, calls = 0; const ea: string[] = [], eb: string[] = []; a.animator.onEvent(e => ea.push(e.n)); b.animator.onEvent(e => eb.push(e.n));
      for (let i = 0; i < 1500; i++) {
        if (i % 47 === 0) { const n = L[Math.floor(r() * L.length)]; for (const c of [a, b]) c.animator.play(n, { restart: true, fade: .12 }); plays++; } if (i % 200 === 150) for (const c of [a, b]) c.animator.toLocomotion();
        const f = frame(i % 61 > 56 ? 0 : 1 / 60); for (const c of [a, b]) { c.animator.setLocomotion(1, 2); c.update(f); } a.weapon(s); b.weapon(t); d = Math.max(d, s.base.distanceTo(t.base), s.tip.distanceTo(t.tip), a.rootMotion.distanceTo(b.rootMotion)); // what is drawn, and where rules think it is
        const gap = () => { b.worldPos('hand_r', P); return O.setFromMatrixPosition(b.bones.hand_r.matrixWorld).distanceTo(P); }; off = Math.max(off, gap()); if (i % 7 === 3) { b.showNow(); near = Math.max(near, gap()); calls++; }
      }
      out.push({ name: `retro keeps weapon, root motion and events, ${id}`, ok: d < 1e-12 && ea.join() === eb.join(), info: `largest difference ${d} m, ${ea.length} events on both, ${plays} clips` });
      out.push({ name: `retro shows the moment of a contact, ${id}`, ok: near < 1e-5 && off > .05, info: `the drawn hand is up to ${F(off * 100, 0)} cm away from where the rules have it, right after showNow() ${F(near * 1000, 3)} mm (${calls} calls)` });
      const c = await make(id), rate = (secs: number, on: () => boolean, x = 0, z = 0) => { let n = 0, time = 0, last = pose(c); for (let i = 0; i < secs * 120; i++) { c.animator.setLocomotion(x, z); c.update(frame(1 / 120)); const now = pose(c); if (on()) { time += 1 / 120; if (now !== last) n++; } last = now; } return n / Math.max(time, 1e-6); }; c.setStyle('retro'); c.reset(); rate(1.5, () => false);
      const still = rate(5, () => true), walk = (rate(1, () => false, 0, 2), rate(4, () => true, 0, 2)), hit = id === 'knight' ? 'heavy_1' : 'mace_light', C = c.clips.get(hit)!, live = () => { let n = 0; for (const e of C.events) if (e.t <= c.animator.clipTime) n += e.n === 'hit_on' ? 1 : e.n === 'hit_off' ? -1 : 0; return n > 0; }; rate(1, () => false);
      c.animator.play(hit, { restart: true }); const blow = rate(C.duration, live); c.animator.play(hit, { restart: true }); const before = rate(C.events.find(e => e.n === 'trail_on')!.t - .05, () => true);
      out.push({ name: `retro draws as many poses as it takes, ${id}`, ok: still > 6 && still < 10.5 && walk > 12 && walk < 16 && blow > 34 && before > 12 && before < 18, info: `poses per second: ${F(still, 1)} while he stands, ${F(walk, 1)} walking, ${F(before, 1)} while he winds up for ${hit}, ${F(blow, 1)} while the weapon is live` });
    }
    return out;
  },
  /** A blow moves the body and nothing else: chest and head are thrown the way it travels, the stroke that is on its way hits where it would have hit. Centimetres in the world, against a twin that is not hit */
  async blows() {
    const out: Result[] = [], P = new THREE.Vector3(), O = new THREE.Vector3(), s = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, t = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, D = new THREE.Vector3(), h = 1 / 60, cm = (x: number) => F(x * 100, 1);
    for (const id of IDS) {
      const [a, b] = [await make(id), await make(id)], both = (f: (c: Character) => void) => { f(a); f(b); }, far = (n: string) => { a.worldPos(n, P); b.worldPos(n, O); return P.distanceTo(O); };
      // how far within .2 s? The knight is hit from above, on his shield
      const jolt = (strength: number) => { both(c => { c.reset(); if (id === 'knight') c.animator.play('block', { layer: 'upper' }); for (let i = 0; i < 60; i++) c.update(frame(h)); }); a.animator.flinch(id === 'knight' ? D.set(0, -1, 0) : D.set(0, -.3, -1).normalize(), strength); let chest = 0, head = 0, hips = 0; for (let i = 0; i < 12; i++) { both(c => c.update(frame(h))); chest = Math.max(chest, far('spine_03')); head = Math.max(head, far('head')); hips = Math.max(hips, far('pelvis')); } for (let i = 0; i < 90; i++) both(c => c.update(frame(h))); return { chest, head, hips, left: far('head') }; };
      const l = jolt(id === 'knight' ? .5 : .85), g = jolt(id === 'knight' ? 1 : 1.5), say = (x: ReturnType<typeof jolt>) => `chest ${cm(x.chest)}, head ${cm(x.head)}, hips ${cm(x.hips)}`;
      out.push({ name: `a blow shakes ${id}`, ok: (id === 'knight' ? l.chest > .035 && g.chest > .07 && g.head < .3 : l.chest > .1 && g.chest > .2 && g.head < .6) && Math.max(l.left, g.left) < .03, info: `${id === 'knight' ? 'behind his shield, mace_light and mace_heavy' : 'a light and a heavy one'}: ${say(l)}; ${say(g)}. ${cm(Math.max(l.left, g.left))} cm of it are left after 1.7 s` });
      let tip = 0, at = '', root = 0, n = 0; for (const [clip, C] of a.clips) { if (/^t_/.test(clip) || !C.events.some(e => e.n === 'hit_on')) continue; for (let k = 0; k < 14; k++) {
        both(c => { c.reset(); for (let i = 0; i < 10; i++) c.update(frame(h)); c.animator.play(clip, { restart: true, fade: id === 'knight' ? .11 : .28 }); }); const from = C.events.find(e => e.n === 'hit_on')!.t - .3 + k * .1; if (from > C.duration) break;
        for (let i = 0; i < C.duration * 60; i++) { if (i === Math.round(from * 60)) a.animator.flinch(D.set(Math.sin(k * 2), -.3, Math.cos(k * 2)).normalize(), 1.5); both(c => c.update(frame(h))); root = Math.max(root, a.rootMotion.distanceTo(b.rootMotion)); let on = 0; for (const e of C.events) if (e.t <= a.animator.clipTime) on += e.n === 'hit_on' ? 1 : e.n === 'hit_off' ? -1 : 0; if (on > 0) { n++; const d = a.weapon(s).tip.distanceTo(b.weapon(t).tip); if (d > tip) { tip = d; at = `${clip} ${F(a.animator.clipTime, 2)}, hit at ${F(from, 2)}`; } } }
      } }
      out.push({ name: `a blow does not divert a stroke, ${id}`, ok: tip < .06 * a.scale && root === 0 && n > 100, info: `in ${n} pictures with a live weapon its tip is at most ${cm(tip)} cm from where it would have been (${at}). Root motion differs by ${root}` });
    }
    return out;
  },
  /** The giant makes room for his weapon while he raises it: his feet step back, they do not slide */
  async pushed() {
    const c = await make('oswald'), v = new THREE.Vector3(), out: Result[] = []; for (const clip of ['mace_light', 'mace_heavy']) {
      const until = c.clips.get(clip)!.events.find(e => e.n === 'hit_on')!.t, H: number[][][] = [[], []]; c.root.position.set(0, 0, 0); c.reset(); for (let i = 0; i < 20; i++) c.update(frame(1 / 60)); c.animator.play(clip, { restart: true, fade: .28 });
      for (let i = 0; i < until * 60; i++) { c.root.position.add(c.rootMotion); c.root.position.z -= 1.4 / 60; c.update(frame(1 / 60)); ['ball_l', 'ball_r'].forEach((n, k) => { c.worldPos(n, v); H[k].push([v.x, v.y, v.z]); }); }
      const cells = H.map(h => { const low = Math.min(...h.map(p => p[1])); let slide = 0; for (let i = 1; i < h.length; i++) if (h[i][1] < low + .03) slide += Math.hypot(h[i][0] - h[i - 1][0], h[i][2] - h[i - 1][2]); return slide; }); out.push({ name: `feet step when he is moved in the middle of ${clip}`, ok: Math.max(...cells) < .3, info: `pushed back at 1.4 m/s for ${F(until, 2)} s: less than 3 cm above the floor the left foot goes ${F(cells[0], 2)} m, the right one ${F(cells[1], 2)} m` });
    } return out;
  },
  /** helper bones: the contract's formula, and no flips where that formula has one */
  async helpers() {
    const c = await make('knight'), r = c.rig, W = new Float64Array(16); let formula = 0, jump = 0, where = ''; const T: [string, string, number][] = [['upperarm_l', 'pauldron_l', .55], ['lowerarm_r', 'couter_r', .5], ['calf_l', 'poleyn_l', .5], ['thigh_r', 'tasset_f_r', .6], ['thigh_l', 'tasset_b_l', .35]]; const rn = rng(9);
    const set = (d: number, x: number, y: number, z: number, a: number) => { const s = Math.sin(a / 2), l = Math.hypot(x, y, z); W[0] = x / l * s; W[1] = y / l * s; W[2] = z / l * s; W[3] = Math.cos(a / 2); c.animator.q.set(r.restQ); qMul(W, 4, W, 0, r.restQ, d * 4); for (let k = 0; k < 4; k++) c.animator.q[d * 4 + k] = W[4 + k]; c.body.pose(0, { x: 0, y: 0, z: 0, yaw: 0, yawRate: 0, scale: 1, goX: 0, goZ: 0, cut: false }, true); };
    for (const [d, h, k] of T) for (let n = 0; n < 60; n++) {
      const D = r.need(d), H = r.need(h), x = rn() - .5, y = rn() - .5, z = rn() - .5; const last = new Float64Array(4); let first = true;
      for (let a = -400; a <= 400; a += 1) {
        set(D, x, y, z, a / DEG); const have = r.q.slice(H * 4, H * 4 + 4); if (!first) { const s = qAngle(have, 0, last, 0); if (s > jump) { jump = s; where = `${h} at ${a} deg about ${F(x, 2)},${F(y, 2)},${F(z, 2)}`; } } last.set(have); first = false;
        if (Math.abs(a) < 98) { qMulInv(W, 0, r.q, D * 4, r.restQ, D * 4); qPow(W, 4, W, 0, k); qMul(W, 8, W, 4, r.restQ, H * 4); formula = Math.max(formula, qAngle(W, 8, have, 0)); }
      }
    }
    void qInvMul; return [{ name: 'helper bones follow the contract up to 98 deg', ok: formula < 1e-6, info: `largest deviation ${F(formula * DEG, 5)} deg` }, { name: 'helper bones never flip', ok: jump < 12 / DEG, info: `largest step per degree of the driver ${F(jump * DEG, 2)} deg (${where})` }];
  },
  /** looking at things: never NaN, never an owl */
  async lookat() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id), p = new THREE.Vector3(), H = c.rig.need('head'), S = c.rig.need('spine_03'); let most = 0, step = 0, nan = false, err = 0; const last = new Float64Array(4), V = new Float64Array(8); let first = true;
      for (let i = 0; i < 1600; i++) { const a = i / 1600 * 25, R = i < 800 ? 4 : .05 + 3 * Math.abs(Math.sin(i * .05)); p.set(Math.sin(a) * R, 1.6 * c.scale + (i > 1000 ? 3 * Math.sin(i * .031) : 0), Math.cos(a) * R); if (i % 400 === 399) p.set(0, 1.65 * c.scale, 0); c.lookAt(p); c.update(frame(1 / 60)); qMulInv(V, 0, c.rig.mq, H * 4, c.rig.restMQ, H * 4); qMulInv(V, 4, c.rig.mq, S * 4, c.rig.restMQ, S * 4); const t = qAngle(V, 0, V, 4); most = Math.max(most, t); const q = c.rig.mq.slice(H * 4, H * 4 + 4); if (!first) step = Math.max(step, qAngle(q, 0, last, 0)); last.set(q); first = false; for (const v of c.rig.q) if (!Number.isFinite(v)) nan = true; }
      // straight ahead of the chest and 40 degrees to the side: does the head really point there?
      for (const deg of [-40, 0, 40]) { p.set(Math.sin(deg / DEG) * 6 * c.scale, 1.6 * c.scale, Math.cos(deg / DEG) * 6 * c.scale); for (let i = 0; i < 90; i++) { c.lookAt(p); c.update(frame(1 / 60)); } const f = new THREE.Vector3(0, 0, 1), q = new THREE.Quaternion(), r = new THREE.Quaternion(); q.fromArray(c.rig.mq as unknown as number[], H * 4); r.fromArray(c.rig.restMQ as unknown as number[], H * 4).invert(); f.applyQuaternion(r).applyQuaternion(q); err = Math.max(err, Math.abs(Math.atan2(f.x, f.z) - deg / DEG)); }
      out.push({ name: `look-at ${id}`, ok: !nan && most < 80 / DEG && step < 9 / DEG && err < 8 / DEG, info: `head against chest at most ${F(most * DEG, 1)} deg, at most ${F(step * DEG, 2)} deg per frame, pointing error at +-40 deg ${F(err * DEG, 1)} deg${nan ? ', NaN' : ''}` });
    }
    return out;
  },
  /** planted feet stay where they are, feet stay above the floor */
  async feet() {
    // At the speeds of the fight, not at those of the clips. Human scale, x = right
    const out: Result[] = [], P = CFG.player, B = CFG.boss, k = CFG.bossScale, both = (a: number, b: number) => 1 / Math.hypot(1 / a, 1 / b), da = both(P.lockStrafe, P.lockForward), db = both(P.lockStrafe, P.lockBack);
    for (const id of IDS) {
      const s = id === 'oswald' ? CFG.bossScale : 1; const V: [string, number, number, number][] = id === 'knight' ? [['walk', 0, 1.6, 0], ['walk slowly', 0, .7, 0], ['run', 0, P.runSpeed, 0], ['curve', 0, P.lockForward, 1.5], ['turn', 0, 0, 2.2],
        ['locked: ahead', 0, P.lockForward, 0], ['right', P.lockStrafe, 0, 0], ['left', -P.lockStrafe, 0, 0], ['circling', P.lockStrafe, 0, .8], ['back', 0, -P.lockBack, 0], ['ahead right', da, da, 0], ['ahead left', -da, da, 0], ['back right', db, -db, 0], ['back left', -db, -db, 0],
        ['shield: right', P.blockSpeed, 0, 0], ['left', -P.blockSpeed, 0, 0], ['back', 0, -P.blockSpeed, 0], ['flask: left', -P.drinkSpeed, 0, 0]]
        : [['walk', 0, B.walkSpeed / k, 0], ['stalk', 0, .6, 0], ['approach', 0, B.approachSpeed / k, 0], ['drift right', 1.15 / k, .125, 0], ['drift left', -1.15 / k, .125, 0], ['leaning on', 1.15 / k, .45, 0], ['giving way', -1.15 / k, -.35, 0], ['back', 0, -.35, 0], ['sidestep', 1.1, 0, 0], ['turn', 0, 0, 1.6]];
      const lines: string[] = []; let worst = 0, depth = 0, skid = 0;
      for (const [n, vx, vz, yaw] of V) {
        const c = await make(id); const last = [new THREE.Vector3(), new THREE.Vector3()], now = new THREE.Vector3(), floor = c.rig.restMP[c.rig.need('ball_l') * 3 + 1] + .02; let slide = 0, frames = 0, steps = 0, held = 0, loose = 0, low = 0, skate = 0, stood = 0; const was = ['', '']; c.animator.onEvent(e => { if (e.n === 'step_l' || e.n === 'step_r') steps++; });
        for (let i = 0; i < 300; i++) {
          const h = 1 / 60; c.root.rotation.y += yaw * h; const a = Math.sin(c.root.rotation.y), b = Math.cos(c.root.rotation.y); c.root.position.x += (vz * a - vx * b) * s * h; c.root.position.z += (vz * b + vx * a) * s * h; c.animator.setLocomotion(vx * s, vz * s); c.update(frame(h)); let any = false, still = Infinity;
          for (let k = 0; k < 2; k++) {
            c.worldPos(k ? 'ball_r' : 'ball_l', now); const y = now.y / s, f = c.body.footState()[k], v = Math.hypot(now.x - last[k].x, now.z - last[k].z) / h / s; if (i > 60) depth = Math.min(depth, y);
            if (y < floor) still = Math.min(still, v);
            if (i > 60) { if (f.mode === 'locked' && was[k] === 'locked') { any = true; slide += v; frames++; } else if (f.mode === 'free' && y < floor - .01) { loose += v; low++; } } last[k].copy(now); was[k] = f.mode;
          }
          if (any && i > 60) held++; if (i > 60 && still < Infinity) { skate += still; stood++; }
        }
        const v = slide / Math.max(1, frames), sp = Math.max(.6, Math.hypot(vx, vz)), sk = skate / Math.max(1, stood), M = c.animator.mix(); worst = Math.max(worst, v / sp); skid = Math.max(skid, sk);
        lines.push(`${n.padEnd(14)}${F(Math.hypot(vx, vz), 2)} m/s: skates ${F(sk, 2)} m/s, a foot is held ${F(held / 2.39, 0)} % of the time and slips ${F(v, 3)}, free on the floor ${low} frames at ${F(loose / Math.max(1, low), 2)}, ${F(steps / 5, 1)} steps/s, cadence x${F(M.pace, 2)}, stride x${F(c.animator.stretch, 2)}, legs turned ${F(M.veer * DEG, 0)}`);
      }
      out.push({ name: `feet ${id}`, ok: worst < .05 && depth > -.03 && skid < .2, info: `the foot that carries him skates at most ${F(skid, 2)} m/s, lowest ball of a foot ${F(depth * 1000, 0)} mm\n     ` + lines.join('\n     ') });
    }
    return out;
  },
  /** A minute of fighting at a bad frame rate, with teleports and hit-stops: the cloth stays whole, outside the body, and comes to rest again */
  async cloth() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id, true), S = c.scale, L = names(c), r = rng(id === 'knight' ? 21 : 22), pieces = c.attachments; if (!pieces.length) { out.push({ name: `cloth ${id}`, ok: false, info: 'there is none' }); continue; }
      let sunk = 0, nan = 0, jumps = 0, t = 0, frames = 0, thread = 1, long = 0, reach = 0, deep = 0, inside = 0, points = 0, v0 = 0, v1 = 0, vx = 0, vz = 0, turn = 0, next = 0, port = 6; const worst = pieces.map(() => ({ stretch: 1, where: '' })), root = c.root.position;
      while (t < 60) {
        const dt = r() < .03 ? 0 : r() < .03 ? .1 : .008 + r() * r() * .05; t += dt; frames++;
        if (t > next) { next = t + .2 + r() * 1.4; const roll = r(); if (roll < .5) c.animator.play(L[Math.floor(r() * L.length)], { restart: true, fade: .15 }); else c.animator.toLocomotion(.2); vx = (r() - .5) * 5 * S; vz = (r() - .3) * 6 * S; turn = (r() - .5) * 14 / S; }
        if (t > port) { port += 6; jumps++; root.set((r() - .5) * 200, 0, (r() - .5) * 200); c.root.rotation.y = r() * 6; }
        const k = 1 - Math.exp(-8 * dt), walk = !c.animator.clip; v0 += ((walk ? vx : 0) - v0) * k; v1 += ((walk ? vz : 0) - v1) * k; c.root.rotation.y += turn * dt; const a = Math.sin(c.root.rotation.y), b = Math.cos(c.root.rotation.y); root.x += (v1 * a - v0 * b) * dt; root.z += (v1 * b + v0 * a) * dt; c.animator.setLocomotion(v0, v1); c.update(frame(dt));
        pieces.forEach((p, i) => {
          const m = p.measure(); for (const x of p.p) if (!Number.isFinite(x)) nan++; for (const x of p.mesh.geometry.attributes.position.array) if (!Number.isFinite(x)) nan++; if (dt === 0) return;
          let under = false; for (let j = 1; j < p.cols * 3; j += 3) if (p.p[j] < root.y - .02) under = true; if (under) { sunk++; return; } // the clip pushes the pins below the floor: nothing the cloth could do
          thread = Math.max(thread, m.stretch); long = Math.max(long, m.long); if (m.stretch > worst[i].stretch) worst[i] = { stretch: m.stretch, where: `${p.mesh.name} ${m.at} ${F(m.stretch, 2)} at ${F(t, 2)} s in ${c.animator.clip ?? 'locomotion'} ${F(c.animator.clipTime, 2)}, dt ${F(dt * 1000, 0)} ms` }; deep = Math.max(deep, m.depth); inside += m.inside; points += p.n;
          for (let j = 0; j < p.p.length; j += 3) reach = Math.max(reach, Math.hypot(p.p[j] - root.x, p.p[j + 1] - root.y - S, p.p[j + 2] - root.z) / S);
        });
      }
      out.push({ name: `cloth ${id}: 60 s, ${frames} uneven frames, ${jumps} teleports`, ok: nan === 0 && long < 1.12 && thread < 1.18 && reach < 2 && inside / points < .01, info: `${pieces.map(p => `${p.mesh.name} ${p.cols}x${p.rows}`).join(', ')}. ${nan} bad numbers. Longest thread ${F(thread, 2)} of its length (${worst.map(w => w.where).join('; ')}; ${sunk} times left out because the clip has the pins below the floor), farthest from its pin ${F(long, 3)}. Never more than ${F(reach, 2)} m from the hips (human scale). ${F(100 * inside / points, 2)} % of the points more than 1.5 cm inside the body, deepest ${F(deep * 100, 1)} cm` });
      // back to idle: does it hang still, and in the same way at any frame rate?
      const shapes: Float64Array[] = []; let speed = 0, shake = 0;
      for (const dt of [1 / 144, 1 / 60, 1 / 25]) {
        c.reset(); for (const p of pieces) p.gust = 0; c.update(frame(dt)); for (let i = 0; i < 4 / dt; i++) c.update(frame(dt)); const at = pieces.map(p => Float64Array.from(p.p)); let sum = 0, n = 0, wobble = 0; const last = at.map(x => x.slice()), was = at.map(x => new Float64Array(x.length));
        for (let i = 0; i < 1 / dt; i++) { c.update(frame(dt)); pieces.forEach((p, k) => { for (let j = 0; j < p.p.length; j++) { const d = (p.p[j] - last[k][j]) / dt; sum += d * d; n++; wobble = Math.max(wobble, Math.abs(d - was[k][j]) * dt * (i > 1 ? 1 : 0)); was[k][j] = d; last[k][j] = p.p[j]; } }); }
        speed = Math.max(speed, Math.sqrt(sum / n * 3)); shake = Math.max(shake, wobble); shapes.push(Float64Array.from(at.flatMap(x => [...x])));
      }
      let differ = 0; for (let j = 0; j < shapes[0].length; j += 3) for (const k of [0, 2]) differ = Math.max(differ, Math.hypot(shapes[k][j] - shapes[1][j], shapes[k][j + 1] - shapes[1][j + 1], shapes[k][j + 2] - shapes[1][j + 2]) / S);
      out.push({ name: `cloth ${id} comes to rest`, ok: speed < .06 * S && shake < .006 * S && differ < .06, info: `five seconds later, without wind and with the body breathing: ${F(speed * 1000, 1)} mm/s on average, largest twitch of a point in one frame ${F(shake * 1000, 1)} mm, hangs at 25 and 144 fps within ${F(differ * 100, 1)} cm of 60 fps` });
      for (const p of pieces) p.gust = null;
    }
    return out;
  },
  /** After whatever he has done, the cloth hangs still once he stands: no fold may flicker between two places. More of the same, over three times as many situations: art/oswald/restless.mjs */
  async calm() {
    const out: Result[] = [], h = 1 / 60;
    for (const id of IDS) {
      const c = await make(id, true), S = c.scale, L = names(c).filter(n => n !== 'death'), r = rng(123), pieces = c.attachments, bad: string[] = []; let most = 0, jumps = 0; const N = id === 'oswald' ? 30 : 15;
      for (let j = 0; j < N; j++) {
        const clip = L[Math.floor(r() * L.length)], walk = r() < .4, vx = (r() - .5) * 2 * S, vz = (r() - .3) * 2 * S, turn = (r() - .5) * 3, long = 1.2 + r() * 2.6, a = c.animator; a.toLocomotion(.2); if (!walk) a.play(clip, { restart: true, fade: .15 });
        for (let i = 0; i < long * 60; i++) { if (walk) { c.root.rotation.y += turn * h; const s = Math.sin(c.root.rotation.y), k = Math.cos(c.root.rotation.y); c.root.position.x += (vz * s - vx * k) * h; c.root.position.z += (vz * k + vx * s) * h; a.setLocomotion(vx, vz); } c.update(frame(h)); } a.setLocomotion(0, 0); a.toLocomotion(.35); for (let i = 0; i < 190; i++) c.update(frame(h));
        const last = pieces.map(p => p.p.slice()), was = pieces.map(p => new Float64Array(p.p.length)); let own = 0; for (let i = 0; i < 60; i++) { c.update(frame(h)); pieces.forEach((p, k) => { for (let q = 0; q < p.p.length; q++) { const d = p.p[q] - last[k][q], w = i > 1 ? Math.abs(d - was[k][q]) : 0; if (w > own) own = w; if (w > .006 * S) jumps++; was[k][q] = d; last[k][q] = p.p[q]; } }); }
        most = Math.max(most, own); if (own > .006 * S) bad.push(`${F(long, 1)} s of ${walk ? 'walking' : clip}: ${F(own * 1000, 0)} mm`);
      }
      out.push({ name: `cloth hangs still once he stands, ${id}`, ok: jumps <= N / 5 && most < .015 * S, info: `${N} situations. In ${bad.length} of them a point jumps by more than ${F(6 * S, 0)} mm from one picture to the next (${jumps} times), at most ${F(most * 1000, 1)} mm${bad.length ? ` (${bad.join('; ')})` : ''}` });
    }
    return out;
  },
  /** A new try begins without a hitch: how the cloth hangs in the poses in which fights begin is known. It is always the same, and nothing falls into place afterwards */
  async retry() {
    const out: Result[] = [];
    for (const id of IDS) {
      const c = await make(id, true), pieces = c.attachments, r = rng(3), shape = () => pieces.map(p => p.p.slice()), apart = (x: Float64Array[], y: Float64Array[]) => Math.max(...x.map((v, k) => v.reduce((m, q, i) => Math.max(m, Math.abs(q - y[k][i])), 0))), mid = (v: number[]) => v.sort((x, y) => x - y)[v.length >> 1];
      const go = () => { const t = performance.now(); c.update(frame(1 / 60)); return performance.now() - t; };
      for (const pose of id === 'oswald' ? ['idle', 'kneel'] : ['idle']) {
        const begin = () => { c.root.position.set(3, 0, -2); c.root.rotation.y = 2; c.reset(); if (pose !== 'idle') c.animator.play(pose, { fade: 0 }); return go(); }, starts: number[] = [], others: number[] = []; let differ = 0, first: Float64Array[] | null = null, move = 0;
        for (let k = 0; k < 15; k++) { starts.push(begin()); const now = shape(); first ??= now; differ = Math.max(differ, apart(first, now)); for (let i = 0; i < 40; i++) { c.root.position.x += (r() - .5) * .3; c.root.rotation.y += r() * .2; others.push(go()); } }
        begin(); for (let i = 0; i < 30; i++) { const a = shape(); go(); move = Math.max(move, apart(a, shape())); }
        const s = mid(starts), o = mid(others); out.push({ name: `a new try costs nothing, ${id} ${pose}`, ok: differ === 0 && s < 3 * o + .5 && move < .01 * c.scale, info: `the first picture after reset() takes ${F(s, 2)} ms, any other one ${F(o, 2)}. 15 tries hang the same to the last digit (difference ${differ}). In the first half second no point moves by more than ${F(move * 1000, 1)} mm from one picture to the next` });
      }
    }
    return out;
  },
  /** Nothing comes through what hangs at the back: not the skirt through the cape, not the thorns and studs below them. Seen from behind while the body stands, walks and swings back for a blow */
  async layers() {
    const out: Result[] = [], V = new THREE.Vector3(), I = new THREE.Matrix4(); type Skin = THREE.SkinnedMesh;
    const past = (m: Map<number, number>, x: number, y: number, z: number) => { const s = m.get(cell(x, y)); return s === undefined || s - z > .2 ? 0 : s - z; }; // farther out is another part of the body, a heel for example
    for (const id of IDS) {
      const c = await make(id, true), pieces = c.attachments.filter(p => p.behind), skins: { m: Skin; v: number[][] }[] = [], a = c.animator; let looked = 0, worst = 0, where = '', bad = 0, far = 0, seen = 0; if (!pieces.length) { out.push({ name: `layers ${id}`, ok: false, info: 'nothing hangs at the back' }); continue; }
      const modelled = pieces.map(p => raster(p.restP, p.cols, p.rows, 0)); asModelled(c); c.root.traverse(o => { if ((o as Skin).isSkinnedMesh) skins.push({ m: o as Skin, v: pieces.map(() => []) }); });
      // Which vertices could come through? Those of trunk and hips which the modelled cloth covers. What lies on top of it (cowl, belt) stays there
      for (const { m, v } of skins) { const read = restReader(m, c.scene), si = m.geometry.attributes.skinIndex; for (let i = 0; i < si.count; i++) { if (!/^(pelvis|spine_0[123]|tasset_b_[lr]|thigh_[lr])$/.test(m.skeleton.bones[si.getX(i)].name)) continue; read(i, V); pieces.forEach((_, k) => { const d = past(modelled[k], V.x, V.y, V.z); if (d < .02 && modelled[k].has(cell(V.x, V.y))) v[k].push(i); }); } }
      const turned = new THREE.Quaternion(), rested = new THREE.Quaternion(), chest = c.rig.need('spine_03') * 4;
      const look = (what: string) => {
        turned.fromArray(c.rig.mq as unknown as number[], chest).multiply(rested.fromArray(c.rig.restMQ as unknown as number[], chest).invert()); if (V.set(0, 0, 1).applyQuaternion(turned).z < .75) return; // twisted or bent: from behind one sees the chest
        looked++; I.copy(c.root.matrixWorld).invert();
        pieces.forEach((p, k) => {
          const s = raster(p.mesh.geometry.attributes.position.array, (p.cols - 1) * 3 + 1, (p.rows - 1) * 3 + 1, 12), test = (x: number, y: number, z: number, who: string) => { const d = past(s, x, y, z); seen++; if (d > .006) bad++; if (d > .03) far++; if (d > worst) { worst = d; where = `${who} through ${p.mesh.name}, ${what}`; } };
          for (const { m, v } of skins) for (const i of v[k]) { m.getVertexPosition(i, V); V.applyMatrix4(m.matrixWorld).applyMatrix4(I); test(V.x, V.y, V.z, `${m.name} ${m.skeleton.bones[m.geometry.attributes.skinIndex.getX(i)].name}`); }
          for (const q of pieces) if (q.belt && !p.belt) { const P = q.mesh.geometry.attributes.position.array; for (let i = 0; i < P.length; i += 3) test(P[i], P[i + 1], P[i + 2], q.mesh.name); }
        });
      };
      const go = (what: string, s: number, vx: number, vz: number, each: number) => { a.setLocomotion(vx, vz); for (let i = 0; i < s * 60; i++) { c.root.position.x -= vx / 60; c.root.position.z += vz / 60; c.update(frame(1 / 60)); if (i % each === each - 1) look(what); } };
      const k = c.scale; go('standing', 2, 0, 0, 20); go('walking', 3, 0, 1.3 * k, 9); go('back', 2, 0, -1.1 * k, 12); go('sideways', 2, 1.2 * k, 0, 12); go('the other way', 2, -1.2 * k, 0, 12); a.setLocomotion(0, 0);
      const clip = id === 'knight' ? 'heavy_1' : 'mace_heavy', until = (c.clips.get(clip)?.events.find(e => e.n === 'hit_on')?.t ?? 1) * 60; a.play(clip, { restart: true }); for (let i = 0; i < until; i++) { c.update(frame(1 / 60)); if (i % 4 === 3) look(`${clip} ${F(i / 60, 2)}`); }
      out.push({ name: `layers ${id}`, ok: bad / seen < .0005 && far / seen < .0001, info: `${looked} pictures from behind, ${F(seen / 1e6, 1)} million vertices below ${pieces.map(p => p.mesh.name).join(' and ')}: ${F(100 * bad / seen, 3)} % stand out more than 6 mm (human scale), ${F(100 * far / seen, 3)} % more than 30 mm, at most ${F(worst * 1000, 0)} mm (${where || 'nowhere'})` });
    }
    return out;
  },
  /**
   * The top of what hangs from the belt, in every clip. Seen from the hips and unrolled round the trunk: what the modelled cloth covers stays below it, and the belt,
   * the buckle and the lames that were modelled over it stay on top of it. Not while the body lies on the floor: there the cloth is squeezed between the two, where nobody sees it.
   */
  async belt() {
    const out: Result[] = [], V = new THREE.Vector3(), Q = new THREE.Quaternion(), Q0 = new THREE.Quaternion(), P0 = new THREE.Vector3(), P1 = new THREE.Vector3(), ROWS = 5;
    for (const id of IDS) {
      const c = await make(id, true), a = c.animator, k = c.scale, hips = c.rig.need('pelvis'), skins: THREE.SkinnedMesh[] = []; asModelled(c); c.root.traverse(o => { if ((o as THREE.SkinnedMesh).isSkinnedMesh) skins.push(o as THREE.SkinnedMesh); });
      Q0.fromArray(c.rig.restMQ as unknown as number[], hips * 4).invert(); P0.fromArray(c.rig.restMP as unknown as number[], hips * 3);
      const parts = c.attachments.filter(p => p.belt).map(p => {
        const axis = c.colliders!.rest[5 * 3 + 2], turn = p.behind ? -1 : 1, unroll = (x: number, y: number, z: number, o: number[] | Float64Array, i: number) => { o[i] = Math.atan2(x, (z - axis) * turn) * .15; o[i + 1] = y; o[i + 2] = -Math.hypot(x, z - axis); };
        const flat = new Float64Array(p.cols * ROWS * 3), t = [0, 0, 0], below: number[] = [], above: number[] = []; for (let i = 0; i < flat.length; i += 3) unroll(p.restP[i], p.restP[i + 1], p.restP[i + 2], flat, i); const m = raster(flat, p.cols, ROWS, 0);
        for (const s of skins) { const read = restReader(s, c.scene), si = s.geometry.attributes.skinIndex, sw = s.geometry.attributes.skinWeight; for (let i = 0; i < si.count; i++) {
          let w = 0; for (let q = 0; q < 4; q++) if (s.skeleton.bones[si.getComponent(i, q)].name === 'pelvis') w += sw.getComponent(i, q); if (w < .9) continue;
          read(i, V); unroll(V.x, V.y, V.z, t, 0); const d = m.get(cell(t[0], t[1])); if (d === undefined) continue; const e = d - t[2]; if (e > .06 || e < -.05 || Math.abs(e) < .003) continue; (e > 0 ? above : below).push(V.x, V.y, V.z); // farther off is a hand or the other side
        } }
        const cols = (p.cols - 1) * 3 + 1, rows = (ROWS - 1) * 3 + 1; return { p, cols, rows, unroll, below, above, flat: new Float64Array(cols * rows * 3), through: 0, eaten: 0, deep: 0, far: 0, whereT: '', whereE: '' };
      });
      let pictures = 0, lying = 0; const t = [0, 0, 0], look = (what: string) => {
        if (c.rig.mp[hips * 3 + 1] < .35) { lying++; return; }
        pictures++; Q.fromArray(c.rig.mq as unknown as number[], hips * 4).multiply(Q0).invert(); P1.fromArray(c.rig.mp as unknown as number[], hips * 3);
        for (const s of parts) {
          const D = s.p.mesh.geometry.attributes.position.array; for (let i = 0; i < s.flat.length; i += 3) { V.set(D[i], D[i + 1], D[i + 2]).sub(P1).applyQuaternion(Q).add(P0); s.unroll(V.x, V.y, V.z, s.flat, i); } const m = raster(s.flat, s.cols, s.rows, 0);
          const tell = (L: number[], sign: number, f: (e: number) => void) => { for (let i = 0; i < L.length; i += 3) { s.unroll(L[i], L[i + 1], L[i + 2], t, 0); const d = m.get(cell(t[0], t[1])); if (d !== undefined) f((d - t[2]) * sign); } };
          tell(s.below, 1, e => { if (e > .003) s.through++; if (e > s.far) { s.far = e; s.whereT = what; } }); tell(s.above, -1, e => { if (e > .003) s.eaten++; if (e > s.deep) { s.deep = e; s.whereE = what; } });
        }
      };
      const go = (what: string, x: number, z: number) => { c.reset(); a.setLocomotion(x * k, z * k); for (let i = 1; i < 150; i++) { c.root.position.x -= x * k / 60; c.root.position.z += z * k / 60; c.update(frame(1 / 60)); if (i > 30 && i % 5 === 0) look(what); } a.setLocomotion(0, 0); };
      go('standing', 0, 0); go('walking', 0, 1.3); go('running', 0, 2.3); go('back', 0, -1.1); go('sideways', 1.2, 0);
      for (const [name, clip] of c.clips) { if (/^(idle|walk|run|strafe|t_)/.test(name)) continue; c.reset(); for (let i = 0; i < 40; i++) c.update(frame(1 / 60)); a.play(name, { restart: true }); for (let i = 0; i < Math.min(clip.duration, 5) * 60; i++) { c.update(frame(1 / 60)); if (i % 5 === 0) look(`${name} ${F(i / 60, 2)}`); } }
      for (const s of parts) { const T = s.through / pictures / (s.below.length / 3), E = s.eaten / pictures / (s.above.length / 3); out.push({ name: `belt ${id} ${s.p.mesh.name}`, ok: s.above.length > 60 && T < .005 && s.far < .012 && E < .04, info: `${pictures} pictures from all clips (${lying} more left out, he lies on the floor). Of ${s.below.length / 3} vertices of the hips below its first rows ${F(100 * T)} % come more than 3 mm through it, the farthest ${F(s.far * 1000, 0)} mm (${s.whereT}). Of ${s.above.length / 3} on top of it (belt, buckle, lames) ${F(100 * E)} % vanish below it, the deepest ${F(s.deep * 1000, 0)} mm (${s.whereE})` }); }
    }
    return out;
  },
  /** what one update costs */
  async speed() {
    const cs = [await make('knight', true), await make('oswald', true)], t: number[] = [], seg = { base: new THREE.Vector3(), tip: new THREE.Vector3() }; const look = new THREE.Vector3(0, 1.5, 3);
    const run = (n: number, keep: boolean) => { for (let i = 0; i < n; i++) { const f = frame(1 / 60); if (i % 90 === 0) for (const c of cs) c.animator.play(c.id === 'knight' ? 'light_1' : 'mace_light', { restart: true }); if (i % 90 === 60) for (const c of cs) c.animator.toLocomotion(); const a = performance.now(); for (const c of cs) { c.root.rotation.y += .01; c.animator.setLocomotion(.5, 1.2 * c.scale); c.lookAt(look); c.update(f); c.weapon(seg); } if (keep) t.push(performance.now() - a); } };
    // How fast is this core right now? 20 million multiply-adds, each waiting for the one before, take 44 ms on a free performance core of the machine this was written on
    const gauge = () => { let best = Infinity; for (let k = 0; k < 5; k++) { const a = performance.now(); let x = 1; for (let i = 0; i < 2e7; i++) x = x * .999999 + .000001; best = Math.min(best, performance.now() - a + (x > 2 ? 1 : 0)); } return best / 44; };
    (window as any).__fight = run; // the runner watches the memory from outside while it calls this again: a page cannot measure that itself
    run(400, false); await new Promise(r => setTimeout(r, 50)); const g0 = gauge(); run(1600, true); const slow = Math.max(1, (g0 + gauge()) / 2); t.sort((a, b) => a - b); const m = t[t.length >> 1];
    return [{ name: 'cpu time of both characters', ok: m / slow < 1.5, info: `median ${F(m)} ms, 95 % ${F(t[Math.floor(t.length * .95)])} ms, 99 % ${F(t[Math.floor(t.length * .99)])} ms, on a core that runs ${F(slow, 2)} times slower than a free one: ${F(m / slow)} ms there` }];
  },
};

export async function runChecks(only: string | null): Promise<Result[]> {
  const out: Result[] = []; const want = only ? only.split(',') : Object.keys(CHECKS).filter(k => k !== 'clips');
  for (const k of want) { const t = performance.now(); try { out.push(...await CHECKS[k]()); } catch (e) { out.push({ name: k, ok: false, info: String((e as Error).stack ?? e) }); } console.log(`[check] ${k} ${Math.round(performance.now() - t)} ms`); await new Promise(r => setTimeout(r)); }
  return out;
}
