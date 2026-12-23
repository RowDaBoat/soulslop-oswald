/** Every effect by itself, on a loop, in both looks.
 *  ?fx=swing|heavy|sword|mace|combo|drag|slam|circlet|ring|parry|block|guardbreak|hitboss|hitboss2|hurt|potion|death|dead|rise|eyes|lock|step|torch|brazier|atmos|gate
 *  &style=souls|retro  &t=0.35 (stop at that moment)  &speed=0.25  &manual=1 (window.__vfx.seek(t) moves the clock)  &cam=x,y,z,tx,ty,tz  &fov=45  &hud=0
 *  &stack=real|own    real (default) = the game's renderer, room and characters.  own = a small stand-in for all three, for the day one of them is broken
 *  Keys: F1 swaps the look, left/right = previous/next effect, space = pause. */
import * as THREE from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import * as T from 'three/tsl';
import { EventBus } from '../src/core/events';
import { CFG } from '../src/core/config';
import type { ArenaData, ClipEvent, ClipLibrary, Frame, ICharacter, Projectile, Segment, ShockwaveState, StyleName, World } from '../src/core/types';
import { createVfx } from '../src/vfx';
import { LAYER, retroSize, sceneDepthTexture, vfxLights } from '../src/render/api';

const q = new URLSearchParams(location.search), num = (k: string, d: number) => Number(q.get(k) ?? d), tsl = T as any, V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
type Track = { who: 'k' | 'b'; clip: string; at: number; rate?: number; from?: number };
/** a fighter whose clips follow the clock of the page */
interface Body { ch: ICharacter; /** fires clip events */ tick(t: number, dt: number, tracks: Track[]): void; reset(): void }
interface Stage { renderer: THREE.WebGPURenderer; knight: Body; boss: Body; draw(f: Frame): void; setStyle(s: StyleName): void; resize(): void; compile(): Promise<void> }

const data: ArenaData = await (await fetch('/assets/env/arena.json')).json(); let style: StyleName = q.get('style') === 'retro' ? 'retro' : 'souls';
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(num('fov', 45), innerWidth / innerHeight, .05, 200), events = new EventBus();
const projectiles: Projectile[] = Array.from({ length: 3 }, (_, i) => ({ id: i, alive: false, phase: 'held', age: 0, pos: V(), vel: V(), radius: CFG.boss.circlet.radius })), waves: ShockwaveState[] = [{ id: 0, alive: false, center: V(), radius: 0, maxRadius: CFG.boss.shockwave.maxRadius, age: 0 }];
const w = { scene, camera, events, arena: { data, group: new THREE.Group(), isCut: () => false, darkAt: () => 0 }, combat: { projectiles, shockwaves: waves }, camRig: { mode: 'orbit', target: null }, flow: 'loading', style: 'souls', paused: false } as unknown as World; const vfx = createVfx(); w.vfx = vfx;

/** a weapon to look at while the models have none */
function standInWeapon(ch: ICharacter): THREE.Group | null {
  let has = false; ch.root.traverse(o => { if (/^(Sword|Mace)$/.test(o.name)) has = true; }); if (has) return null; const boss = ch.id === 'oswald', g = new THREE.Group(), steel = new THREE.MeshStandardMaterial({ color: boss ? 0x101014 : 0x9aa2ad, metalness: 1, roughness: .3, name: 'steel' }); g.name = boss ? 'Mace' : 'Sword';
  const add = (geo: THREE.BufferGeometry, y: number) => { const m = new THREE.Mesh(geo, steel); m.position.y = y; m.frustumCulled = false; m.castShadow = true; g.add(m); }, sh = (p: number[][]) => new THREE.Shape(p.map(a => new THREE.Vector2(a[0], a[1])));
  if (!boss) { add(new THREE.ExtrudeGeometry(sh([[-.023, .1], [-.018, .8], [0, .92], [.018, .8], [.023, .1]]), { depth: .004, bevelEnabled: true, bevelSize: .002, bevelThickness: .003, bevelSegments: 1 }), 0); add(new THREE.BoxGeometry(.2, .02, .025), .09); add(new THREE.CylinderGeometry(.013, .013, .2, 8), 0); }
  else { for (let i = 0; i < 7; i++) { const e = new THREE.ExtrudeGeometry(sh([[.03, -.17], [.1, -.13], [.165, -.03], [.15, .06], [.07, .15], [.03, .17]]), { depth: .016, bevelEnabled: true, bevelSize: .005, bevelThickness: .006, bevelSegments: 1 }); e.translate(0, 0, -.008); e.rotateY(i / 7 * Math.PI * 2); add(e, 1.15); } add(new THREE.CylinderGeometry(.055, .045, .36, 10), 1.15); add(new THREE.CylinderGeometry(.021, .024, 1.4, 8), .42); add(new THREE.ConeGeometry(.03, .12, 8), 1.38); }
  ch.bones.weapon_r.add(g); return g;
}

/* ------------------------------------------------------------------ the game's own renderer, room and bodies */
async function realStage(): Promise<Stage> {
  const [{ createRenderStack }, { loadArena }, { loadCharacter }] = await Promise.all([import('../src/render'), import('../src/arena'), import('../src/characters')]); const st = createRenderStack(); w.render = st; const r = st.createRenderer?.() ?? new THREE.WebGPURenderer(); w.renderer = r; document.body.append(r.domElement); await r.init(); r.frameAutoUpdate = false;
  await st.init(w); st.auto = false; st.resize(innerWidth, innerHeight); w.arena = await loadArena(w); const [k, b] = await Promise.all([loadCharacter('knight', w), loadCharacter('oswald', w)]); for (const c of [k, b]) { const g = standInWeapon(c); if (g) st.adopt(g, 'prop'); }
  const body = (ch: ICharacter, who: 'k' | 'b'): Body => { let cur: Track | null = null, has = false; ch.animator.onEvent(e => clipEvent(who, e)); return { ch, reset() { cur = null; has = false; ch.reset?.(); }, tick(t, dt, tracks) {
    let want: Track | null = null; for (const x of tracks) if (t >= x.at) want = x; if (want !== cur || !has) { has = true; cur = want; const loco = /^(run_f|walk_f)$/.exec(want?.clip ?? ''); if (want && !loco) ch.animator.play(want.clip, { fade: .06, restart: true, speed: want.rate ?? 1, startAt: want.from ?? 0 }); else { ch.animator.setLocomotion(0, loco ? CFG.player.runSpeed : 0); ch.animator.toLocomotion(.15); } }
    ch.update({ dt, realDt: dt, time: total, frame }); } }; };
  return { renderer: r, knight: body(k, 'k'), boss: body(b, 'b'), draw(f) { r.updateFrame(f.realDt); st.render(f); }, setStyle(s) { st.setStyle(s); k.setStyle(s); b.setStyle(s); w.arena.setStyle(s); }, resize() { st.resize(innerWidth, innerHeight); }, async compile() { await st.precompile(); } };
}

/* ------------------------------------------------------------------ stand-ins: small renderer, bare room, clips by time */
async function ownStage(): Promise<Stage> {
  const r = new THREE.WebGPURenderer({ antialias: false }); w.renderer = r; r.setSize(innerWidth, innerHeight); document.body.append(r.domElement); await r.init(); scene.background = new THREE.Color(0x020304); w.render = { style, adopt() {}, fx: {} } as any;
  const mk = (n: THREE.MagnificationTextureFilter) => { const t = new THREE.RenderTarget(4, 4, { type: THREE.HalfFloatType, magFilter: n, minFilter: n, depthTexture: new THREE.DepthTexture(4, 4) }); t.texture.name = 'output'; return t; };
  const A = mk(THREE.LinearFilter), B = mk(THREE.NearestFilter), z = [0, 1].map(() => new THREE.RenderTarget(4, 4, { type: THREE.FloatType, format: THREE.RedFormat, magFilter: THREE.NearestFilter, minFilter: THREE.NearestFilter, depthBuffer: false }));
  const quadZ = [A, B].map(t => { const m = new THREE.NodeMaterial(); m.fragmentNode = tsl.vec4(tsl.perspectiveDepthToViewZ(tsl.texture(t.depthTexture), tsl.uniform(camera.near), tsl.uniform(camera.far)), 0, 0, 1); return new THREE.QuadMesh(m); });
  const souls = new THREE.RenderPipeline(r), retro = new THREE.RenderPipeline(r); souls.outputNode = tsl.texture(A.texture).add(bloom(tsl.texture(A.texture), .5, .55, 1)); retro.outputNode = tsl.texture(B.texture); r.toneMappingExposure = 1.15;
  const go = (t: THREE.RenderTarget, i: number, layer: number) => { camera.layers.disableAll(); camera.layers.enable(0); camera.layers.enable(layer); (sceneDepthTexture as any).value = z[i].texture; r.setRenderTarget(t); r.autoClear = true; r.transparent = false; r.opaque = true; r.render(scene, camera); r.setRenderTarget(z[i]); quadZ[i].render(r); r.setRenderTarget(t); r.autoClear = false; r.transparent = true; r.opaque = false; const bg = scene.background; scene.background = null; r.render(scene, camera); scene.background = bg; r.autoClear = true; r.opaque = true; r.setRenderTarget(null); };
  const n = (s: number) => tsl.mx_noise_float(tsl.positionWorld.mul(s)), mf = new THREE.MeshStandardNodeMaterial(); mf.colorNode = tsl.vec3(.17, .165, .16).mul(n(1.3).mul(.25).add(n(7).mul(.2)).add(.9)); mf.roughnessNode = n(2.2).mul(.25).add(.62); mf.normalNode = tsl.bumpMap(n(5).mul(.02).add(n(1.1).mul(.03)));
  const f = new THREE.Mesh(new THREE.PlaneGeometry(26, 32), mf); f.rotation.x = -Math.PI / 2; scene.add(f); const mw = new THREE.MeshStandardNodeMaterial({ side: THREE.DoubleSide, roughness: .95 }); mw.colorNode = tsl.vec3(.13, .125, .12).mul(n(2).mul(.3).add(.9)); const H = data.cameraHull;
  H.forEach((a, i) => { const b = H[(i + 1) % H.length], m = new THREE.Mesh(new THREE.PlaneGeometry(Math.hypot(b[0] - a[0], b[1] - a[1]), 9), mw); m.position.set((a[0] + b[0]) / 2, 4.5, (a[1] + b[1]) / 2); m.rotation.y = -Math.atan2(b[1] - a[1], b[0] - a[0]); scene.add(m); });
  for (const t of data.torches) { const l = new THREE.PointLight(new THREE.Color(...t.color), t.intensity, t.range, 2); l.position.set(...t.pos); scene.add(l); } const moon = new THREE.SpotLight(0x8cadff, 900, 30, .115, .5, 2); moon.position.set(...data.moon.pos); moon.target.position.set(...data.moon.target); scene.add(moon, moon.target, new THREE.HemisphereLight(0x8fa4c8, 0x2a2018, .35)); for (const l of Object.values(vfxLights)) scene.add(l);
  const load = async (id: 'knight' | 'oswald', who: 'k' | 'b'): Promise<Body> => {
    const ld = new GLTFLoader(); ld.setMeshoptDecoder(MeshoptDecoder); const [g, an, lib] = await Promise.all([ld.loadAsync(`/assets/characters/${id}.glb`), ld.loadAsync(`/assets/anims/${id}.glb`), fetch(`/assets/anims/${id}.json`).then(x => x.json() as Promise<ClipLibrary>)]);
    const root = new THREE.Group(), scale = id === 'oswald' ? CFG.bossScale : 1, bones: Record<string, THREE.Bone> = {}; root.scale.setScalar(scale); root.add(g.scene); scene.add(root);
    g.scene.traverse(o => { if ((o as THREE.Bone).isBone) bones[o.name] = o as THREE.Bone; const m = o as THREE.Mesh; if (m.isMesh) { m.frustumCulled = false; if (!(m.material as THREE.MeshStandardMaterial).map) m.material = new THREE.MeshStandardNodeMaterial({ color: id === 'oswald' ? 0x14151a : 0x2c2e33, metalness: .85, roughness: .42 }); } });
    const mixer = new THREE.AnimationMixer(g.scene), acts = new Map(an.animations.map(c => [c.name, mixer.clipAction(c)])); let cur: THREE.AnimationAction | null = null;
    const pose = (c: string, t: number) => { const a = acts.get(c); if (!a) return; if (cur !== a) { mixer.stopAllAction(); a.reset().play(); cur = a; } a.time = lib.clips[c].loop ? t % lib.clips[c].duration : Math.min(t, lib.clips[c].duration - 1e-3); mixer.update(0); root.updateMatrixWorld(true); };
    const ch = { id, root, bones, scale, animator: {}, weapon(o: Segment) { const b = bones.weapon_r; b.updateWorldMatrix(true, false); o.base.set(0, .1, 0).applyMatrix4(b.matrixWorld); o.tip.set(0, id === 'oswald' ? 1.15 : .92, 0).applyMatrix4(b.matrixWorld); return o; }, worldPos(b: string, o: THREE.Vector3) { return bones[b].getWorldPosition(o); } } as unknown as ICharacter; standInWeapon(ch);
    return { ch, reset() { pose('idle', 0); }, tick(t, dt, tracks) { let c: Track | undefined; for (const x of tracks) if (t >= x.at) c = x; if (!c) { pose('idle', t); return; } const rate = c.rate ?? 1, a = (t - c.at) * rate + (c.from ?? 0), b = a - dt * rate, m = lib.clips[c.clip]; if (!m) return; pose(c.clip, a); for (const e of m.events) if (m.loop ? Math.floor((a - e.t) / m.duration) > Math.floor((b - e.t) / m.duration) : e.t > b && e.t <= a) clipEvent(who, e); } };
  };
  const [knight, boss] = await Promise.all([load('knight', 'k'), load('oswald', 'b')]);
  const stage: Stage = { renderer: r, knight, boss, setStyle() {}, resize() { r.setSize(innerWidth, innerHeight); const s = r.getDrawingBufferSize(new THREE.Vector2()), k = Math.round(s.y / 240) || 1, a = Math.floor(s.x / k), b = Math.floor(s.y / k); A.setSize(s.x, s.y); z[0].setSize(s.x, s.y); B.setSize(a, b); z[1].setSize(a, b); retroSize.value.set(a, b); },
    draw() { if (style === 'souls') { go(A, 0, LAYER.souls); r.toneMapping = THREE.AgXToneMapping; souls.render(); } else { go(B, 1, LAYER.retro); r.toneMapping = THREE.NoToneMapping; retro.render(); } }, async compile() { const s = style; for (style of ['souls', 'retro'] as const) stage.draw({} as Frame); style = s; } }; stage.resize(); return stage;
}

/* ------------------------------------------------------------------ clip events become game events, the way gameplay does it */
let kind = 'mace_down', tt = 0, frame = 0, total = 0;
function clipEvent(who: 'k' | 'b', e: ClipEvent) {
  const d = e.data as any, step = (c: ICharacter) => c.worldPos(e.n === 'step_l' ? 'foot_l' : 'foot_r', V()).setY(0);
  if (who === 'k') { const c = knight.ch, h = fx.heavy ? 'heavy' : 'light'; if (e.n === 'trail_on' || e.n === 'trail_off') events.emit('player:trail', { on: e.n === 'trail_on', kind: h }); if (e.n === 'whoosh') events.emit('player:whoosh', { kind: h }); if (e.n === 'step_l' || e.n === 'step_r') events.emit('player:step', { point: step(c), speed: CFG.player.runSpeed }); return; }
  const c = boss.ch, k = (d?.k ?? kind) as any, head = () => c.weapon({ base: V(), tip: V() }).tip.setY(0);
  if (e.n === 'hit_on') kind = d?.k ?? kind; if (e.n === 'trail_on' || e.n === 'trail_off') events.emit('boss:trail', { on: e.n === 'trail_on', kind: k }); if (e.n === 'whoosh') events.emit('boss:whoosh', { kind: k }); if (e.n === 'drag_on' || e.n === 'drag_off') events.emit('boss:drag', { on: e.n === 'drag_on' });
  if (e.n === 'impact') events.emit('boss:impact', { point: head(), kind: k, power: k === 'mace_slam' ? 1 : .6 }); if (e.n === 'step_l' || e.n === 'step_r') events.emit('boss:step', { point: step(c) });
  if (e.n === 'shockwave') { const o = waves[0]; o.id++; o.alive = true; o.age = 0; o.radius = .4; o.center.copy(head()); events.emit('shockwave', o); }
  if (e.n === 'conjure') { const o = projectiles[d.i]; o.id += 3; o.alive = true; o.phase = 'held'; o.age = 0; o.reflected = false; if (fx.hold) o.pos.fromArray(fx.hold); else c.worldPos('hand_l', o.pos); events.emit('circlet:conjure', o); }
  if (e.n === 'shoot') { const o = projectiles[d.i]; o.phase = 'flying'; o.age = 0; o.vel.set((d.i - 1) * .4, 0, -1).normalize().multiplyScalar(CFG.boss.circlet.speed); events.emit('circlet:shoot', o); }
}
const burst = (o: Projectile, by: any) => { o.phase = 'burst'; o.alive = false; events.emit('circlet:burst', Object.assign(o, { by })); };

/* ------------------------------------------------------------------ scenes */
const stage = q.get('stack') === 'own' ? await ownStage() : await realStage(); const { knight, boss } = stage;
const target = { id: 'oswald', label: '', alive: true, position: (o: THREE.Vector3) => boss.ch.worldPos('spine_03', o) };
w.player = { character: knight.ch, alive: true, hp: 800, maxHp: 800, state: 'idle', blocking: false } as any; w.boss = { character: boss.ch, alive: true, hp: 2100, maxHp: 2100, state: 'pressure', phase: 1, targets: [target] } as any; w.camRig = { mode: 'orbit', target: null } as any; w.combat = { projectiles, shockwaves: waves } as any;

interface Fx { len: number; cam: number[]; fov?: number; heavy?: boolean; /** where the two stand, [x, z] */ knight?: number[]; boss?: number[]; /** circlets wait here instead of in his hand */ hold?: number[]; /** the camera hangs at this offset from the mace head */ near?: number[]; tracks?: Track[]; on?: [number, () => void][]; tick?(t: number, dt: number): void; begin?(): void }
const point = V(), dir = V(), hit = (o: object) => events.emit('hit', { target: 'boss', kind: 'light', outcome: 'hit', damage: 100, lethal: false, point: point.clone(), dir: dir.clone(), ...o } as any), tele = (attack: any) => () => events.emit('boss:telegraph', { attack });
const at = (p: number[], d: number[], o: object) => () => { point.fromArray(p); dir.fromArray(d).normalize(); hit(o); };
const FX: Record<string, Fx> = {
  sword: { len: 6, cam: [1.1, 1.35, -.2, -.1, .95, -1.55], fov: 40 },
  swing: { len: 2.6, cam: [2.2, 1.75, -4.6, .1, 1.1, -1.2], tracks: [{ who: 'k', clip: 'light_1', at: .15 }, { who: 'k', clip: 'light_2', at: .75 }, { who: 'k', clip: 'light_3', at: 1.35 }] },
  heavy: { len: 2.6, cam: [2.4, 1.9, -4.4, .1, 1.1, -1.2], heavy: true, tracks: [{ who: 'k', clip: 'heavy_1', at: .1 }] },
  mace: { len: 6, cam: [], fov: 42, near: [-.6, .55, -2.3] },
  combo: { len: 5.6, cam: [-4.6, 2.6, -5.4, 0, 1.7, .6], fov: 50, tracks: [{ who: 'b', clip: 'mace_light', at: .1 }], on: [[.1, tele('mace_light')]] },
  slam: { len: 7, cam: [-5.2, 3.0, -6.6, 0, 1.2, .3], fov: 50, tracks: [{ who: 'b', clip: 'mace_heavy', at: .1 }], on: [[.1, tele('mace_heavy')]] },
  circlet: { len: 5, cam: [-3.4, 2.4, -6.2, .4, 1.7, 1.2], fov: 52, knight: [0, -4], boss: [0, 4], tracks: [{ who: 'b', clip: 'circlet', at: .1 }], on: [[.1, tele('circlet')]] },
  drag: { len: 3.2, cam: [-5.2, 2.2, -4.6, -.6, .8, .2], fov: 48, tick: t => { const k = Math.min(1, Math.max(0, (t - .3) / 1.7)); boss.ch.root.position.x = -1.6 + 3.6 * k * k * (3 - 2 * k); }, on: [[.35, () => events.emit('boss:drag', { on: true })], [1.95, () => events.emit('boss:drag', { on: false })]] },
  ring: { len: 3.4, cam: [.5, 1.75, -1.7, 0, 1.6, 0], fov: 40, knight: [-3, 2], boss: [4, 5], hold: [0, 1.6, 0], on: [[.1, () => clipEvent('b', { t: 0, n: 'conjure', data: { i: 0 } })], [2.4, () => burst(projectiles[0], 'wall')]] },
  parry: { len: 1.8, cam: [1.9, 1.7, -3.9, 0, 1.25, -.7], on: [[.15, () => { at([-.1, 1.35, -.85], [.2, -.45, -1], { target: 'player', kind: 'mace_down', outcome: 'parried', damage: 0 })(); events.emit('boss:stagger', { point: point.clone() }); }]] },
  block: { len: 1.2, cam: [1.9, 1.7, -3.9, 0, 1.25, -.7], on: [[.1, at([-.1, 1.2, -.95], [.1, -.35, -1], { target: 'player', kind: 'mace_up', outcome: 'blocked', damage: 25 })]] },
  guardbreak: { len: 1.4, cam: [1.9, 1.7, -3.9, 0, 1.25, -.7], on: [[.1, () => events.emit('player:guardbreak', { point: V(-.1, 1.2, -.95) })]] },
  hitboss: { len: 1.8, cam: [2.6, 1.9, -2.6, 0, 1.6, 1.0], on: [[.1, at([.05, 1.55, 1.0], [-.8, .1, .6], {})]] },
  hitboss2: { len: 1.8, cam: [2.6, 1.9, -2.6, 0, 1.6, 1.0], on: [[.1, at([.05, 1.7, 1.0], [.5, -.7, .5], { kind: 'heavy', damage: 200 })]] },
  hurt: { len: 1.4, cam: [1.9, 1.7, -3.9, 0, 1.25, -.9], on: [[.1, at([0, 1.25, -1.35], [.7, -.2, -.7], { target: 'player', kind: 'mace_circle' })]] },
  potion: { len: 3.2, cam: [1.5, 1.6, -4.2, 0, 1.05, -1.6], fov: 42, tracks: [{ who: 'k', clip: 'drink', at: .1 }], on: [[.1, () => events.emit('player:drink', { phase: 'start', left: 5 })], [.9, () => events.emit('player:drink', { phase: 'heal', left: 4 })]] },
  death: { len: 9, cam: [-3.6, 2.2, -5.2, 0, 1.5, 1.4], fov: 48, tracks: [{ who: 'b', clip: 'death', at: .1 }], on: [[.1, () => { (w.boss as any).alive = false; events.emit('boss:death', {}); }]] },
  dead: { len: 5, cam: [2.4, 1.6, -4.4, 0, .8, -1.5], fov: 45, tracks: [{ who: 'k', clip: 'death', at: .1 }], on: [[.1, () => { (w.player as any).alive = false; events.emit('player:death', {}); }]] },
  rise: { len: 4, cam: [-2.2, 2.2, -3.4, 0, 2.0, 1.4], fov: 46, begin: () => { (w.boss as any).state = 'dormant'; (w as any).flow = 'intro'; }, tracks: [{ who: 'b', clip: 'kneel', at: 0 }, { who: 'b', clip: 'rise', at: 1 }], on: [[1, () => { (w.boss as any).state = 'rise'; events.emit('boss:rise', {}); }]] },
  eyes: { len: 4, cam: [-.5, 3.3, -1.1, 0, 3.3, 1.5], fov: 34, tick: t => { boss.ch.root.rotation.y = Math.PI + Math.sin(t * 3.1) * .55; }, on: [[2, tele('mace_light')]] },
  lock: { len: 3, cam: [0, 2.3, -5.6, 0, 1.9, 0], fov: 50, on: [[.2, () => { Object.assign(w.camRig, { target, mode: 'target' }); events.emit('lock', { target, prev: null }); }], [2.2, () => { Object.assign(w.camRig, { target: null, mode: 'orbit' }); events.emit('lock', { target: null, prev: target }); }]] },
  step: { len: 2.4, cam: [1.7, .9, -3.6, 0, .35, -1.6], fov: 42, tracks: [{ who: 'k', clip: 'run_f', at: 0 }] },
  torch: { len: 4, cam: [], fov: 34 },
  brazier: { len: 4, cam: [], fov: 40 },
  atmos: { len: 8, cam: [0, 2.4, -9.5, 0, 2.6, 2], fov: 58 },
  gate: { len: 6, cam: [2.4, 1.9, -7.4, 0, 1.9, -12.6], fov: 50 },
};
/** looks at the first lamp of a kind from the middle of the room */
const lamp = (kind: string, d: number, up: number): number[] => { const t = data.torches.find(x => x.kind === kind) ?? data.torches[0], [x, y, z] = t.pos, l = Math.hypot(x, z), ux = -x / l, uz = -z / l; return [x + ux * d - uz * d * .45, y + up, z + uz * d + ux * d * .45, x, y + .25, z]; };
FX.torch.cam = lamp('wall', 2.2, .1); FX.brazier.cam = lamp('brazier', 3.4, .5);
const names = Object.keys(FX); let fxName = q.get('fx') ?? 'swing', fx: Fx = FX[fxName] ?? FX.swing;
const head: Segment = { base: V(), tip: V() };
const setCam = () => { if (fx.near && !q.has('cam')) { boss.ch.root.updateMatrixWorld(true); boss.ch.weapon(head); const t = head.tip, n = fx.near; fx.cam = [t.x + n[0], t.y + n[1], t.z + n[2], t.x, t.y + .1, t.z]; } const c = q.get('cam')?.split(',').map(Number) ?? fx.cam; camera.fov = num('fov', fx.fov ?? 45); camera.aspect = innerWidth / innerHeight; camera.position.set(c[0], c[1], c[2]); camera.lookAt(c[3], c[4], c[5]); camera.updateProjectionMatrix(); camera.updateMatrixWorld(); };
const begin = () => { tt = 0; kind = 'mace_down'; events.emit('reset', {}); for (const p of projectiles) p.alive = false; waves[0].alive = false; Object.assign(w.boss, { alive: true, state: 'pressure' }); (w.player as any).alive = true; (w as any).flow = 'fight'; Object.assign(w.camRig, { target: null, mode: 'orbit' }); knight.ch.root.position.set(fx.knight?.[0] ?? 0, 0, fx.knight?.[1] ?? -1.6); knight.ch.root.rotation.y = 0; boss.ch.root.position.set(fx.boss?.[0] ?? 0, 0, fx.boss?.[1] ?? 1.6); boss.ch.root.rotation.y = Math.PI; knight.reset(); boss.reset(); fx.begin?.(); setCam(); };
const F: Frame = { dt: 0, realDt: 0, time: 0, frame: 0 };
/** one step of the clock */
function advance(dt: number) {
  const t0 = tt; tt += dt; total += dt; if (tt >= fx.len) begin(); fx.tick?.(tt, dt); for (const [a, f] of fx.on ?? []) if (a > t0 && a <= tt) f(); knight.tick(tt, dt, fx.tracks?.filter(x => x.who === 'k') ?? []); boss.tick(tt, dt, fx.tracks?.filter(x => x.who === 'b') ?? []);
  for (const o of waves) if (o.alive) { o.age += dt; o.radius += CFG.boss.shockwave.speed * dt; if (o.radius > o.maxRadius) o.alive = false; }
  for (const o of projectiles) if (o.alive) { o.age += dt; if (o.phase === 'held') { if (fx.hold) o.pos.fromArray(fx.hold); else { boss.ch.worldPos('hand_l', o.pos); o.pos.y += .25; o.pos.z -= .2; } } else { const k = knight.ch.root.position, c = V(k.x, 1.2, k.z).sub(o.pos).normalize(); o.vel.normalize().lerp(c, 3 * dt).normalize().multiplyScalar(CFG.boss.circlet.speed); o.pos.addScaledVector(o.vel, dt); if (o.pos.z < k.z + .5 || o.pos.y < .1) burst(o, o.id % 3 === 1 ? 'block' : 'player'); } }
  F.dt = F.realDt = dt; F.time = total; F.frame = frame++; w.arena.update?.(F); vfx.update(F); if (fx.near) setCam();
}
const draw = () => stage.draw(F);

await vfx.init(w); stage.resize(); setCam(); if (style === 'retro') { w.style = style; stage.setStyle(style); } vfx.setStyle(style); vfx.update(F); await stage.compile(); begin();
addEventListener('resize', () => { stage.resize(); setCam(); });
const setStyle = (s: StyleName) => { style = w.style = s; stage.setStyle(s); vfx.setStyle(s); events.emit('style', { style: s }); }, go = (n: string, cam?: number[], fov?: number) => { fxName = n; fx = { ...FX[n] }; if (cam) { fx.cam = cam; fx.near = undefined; } if (fov) fx.fov = fov; begin(); };
addEventListener('keydown', e => { if (e.key === 'F1') { e.preventDefault(); setStyle(style === 'souls' ? 'retro' : 'souls'); } if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') go(names[(names.indexOf(fxName) + (e.key === 'ArrowRight' ? 1 : names.length - 1)) % names.length]); if (e.key === ' ') paused = !paused; });
let paused = false; const DT = 1 / num('fps', 60);
/** Runs the loop from its start up to t. The last steps are drawn one by one, so that the temporal filter has the same past as in the game. Going back restarts the loop; warm = seconds to run before that. */
const seek = (at: number, warm = 0) => { const t = Math.min(at, fx.len - .02); /* past the end of the loop the clock would never arrive */ if (t < tt - 1e-6 || warm) { begin(); for (let i = 0; i < warm * 60; i++) { advance(DT); if (tt + DT * 2 >= fx.len) begin(); } if (warm) begin(); } let n = Math.ceil((t - tt) / DT - 1e-3); if (n <= 0) { draw(); return; } while (tt < t - 1e-4) { advance(Math.min(DT, t - tt)); if (--n < 14) draw(); } };
(window as any).__vfx = { seek, go, setStyle, advance, draw, world: w, names, stage, FX, vfx, get t() { return tt; }, cam: (...c: number[]) => { fx.cam = c; setCam(); } };
if (q.has('t')) seek(num('t', 0), num('warm', 0)); else if (q.get('manual') === '1') draw(); else { let last = 0; const sp = num('speed', 1); stage.renderer.setAnimationLoop((ts: number) => { const d = last ? Math.min((ts - last) / 1000, .05) : 1 / 60; last = ts; if (!paused) advance(d * sp); draw(); if (q.get('hud') !== '0' && frame % 10 === 0) document.getElementById('hud')!.textContent = `${fxName} ${style} ${tt.toFixed(2)}  (F1 look, arrows effect, space pause)`; }); }
await new Promise(r => setTimeout(r, 60)); (window as any).__ready = true;
