/** Watches the fight once per frame: where blade, mace head, hand and eyes are, how fast they move, and which gestures are running. Both looks read from here. */
import * as THREE from 'three/webgpu';
import type { ICharacter, Segment, World } from '../../core/types';
import { dissolve } from '../../render/api';
import { Glide, hyp, smooth } from './util';

export class Weapon {
  readonly seg: Segment = { base: new THREE.Vector3(), tip: new THREE.Vector3() };
  /** velocity of the tip, smoothed a little, and its size in m/s */ readonly vel = new THREE.Vector3(); speed = 0;
  readonly prev = new THREE.Vector3(); readonly mid = new THREE.Vector3(); readonly dir = new THREE.Vector3(0, 1, 0);
  /** swing is running (trail_on..trail_off) */ trail = false; heavy = false; fresh = true;
  update(dt: number) {
    const { base, tip } = this.seg; this.mid.addVectors(base, tip).multiplyScalar(.5); this.dir.subVectors(tip, base).normalize(); if (this.fresh || this.prev.distanceToSquared(tip) > 16) { this.prev.copy(tip); this.vel.set(0, 0, 0); this.fresh = false; }
    if (dt > 1e-4) { const k = 1 - Math.exp(-dt * 40), i = 1 / dt; this.vel.x += ((tip.x - this.prev.x) * i - this.vel.x) * k; this.vel.y += ((tip.y - this.prev.y) * i - this.vel.y) * k; this.vel.z += ((tip.z - this.prev.z) * i - this.vel.z) * k; this.prev.copy(tip); this.speed = this.vel.length(); }
  }
}

export type Telegraph = 'mace_light' | 'mace_heavy' | 'circlet';
/** seconds a wind-up glows if nothing ends it earlier */
const TELE: Record<Telegraph, number> = { mace_light: 1.3, mace_heavy: 1.9, circlet: 1.1 };

/** Where a weapon is on the screen. The retro look holds its poses for a moment, `weapon()` runs on: what is glued to the steel must follow the picture. */
export class Shown {
  readonly seg: Segment = { base: new THREE.Vector3(), tip: new THREE.Vector3() }; readonly dir = new THREE.Vector3(0, 1, 0); /** game time of the picture that is shown */ time = 0;
  private bone: THREE.Object3D | null = null; private root: THREE.Object3D | null = null; private b = new THREE.Vector3(); private t = new THREE.Vector3(); private was = new Float64Array(6);
  bind(c: ICharacter, base: number, tip: number) { this.bone = c.bones.weapon_r ?? null; this.root = c.root; const a = (c as { arms?: { base: ArrayLike<number>; tip: ArrayLike<number> } }).arms; if (a?.tip) { this.b.set(a.base[0], a.base[1], a.base[2]); this.t.set(a.tip[0], a.tip[1], a.tip[2]); } else { this.b.set(0, base, 0); this.t.set(0, tip, 0); } }
  update(exact: Segment, now: number) {
    const { base, tip } = this.seg; if (!this.bone) { base.copy(exact.base); tip.copy(exact.tip); this.time = now; return; }
    base.copy(this.b).applyMatrix4(this.bone.matrixWorld); tip.copy(this.t).applyMatrix4(this.bone.matrixWorld); this.dir.subVectors(tip, base).normalize();
    const a = this.moved(base, 0), b = this.moved(tip, 3); if (a || b || now - this.time > .1 || now < this.time) this.time = now;
  }
  /** Is this point somewhere else on him than in the last picture? Seen from his own place: walking and turning carry a held pose along, they do not make a new one */
  private moved(p: THREE.Vector3, o: number): boolean {
    const e = this.root!.matrixWorld.elements, w = this.was, x = p.x - e[12], y = p.y - e[13], z = p.z - e[14], k = 1 / hyp(e[0], e[1], e[2]);
    const u = (e[0] * x + e[1] * y + e[2] * z) * k, v = (e[4] * x + e[5] * y + e[6] * z) * k, q = (e[8] * x + e[9] * y + e[10] * z) * k; if (hyp(u - w[o], v - w[o + 1], q - w[o + 2]) < 1e-3) return false; w[o] = u; w[o + 1] = v; w[o + 2] = q; return true;
  }
}

export class Rig {
  readonly swordShown = new Shown(); readonly maceShown = new Shown();
  readonly sword = new Weapon(); readonly mace = new Weapon();
  readonly chest = new THREE.Vector3(); readonly feet = new THREE.Vector3(); readonly bossFeet = new THREE.Vector3(); readonly bossChest = new THREE.Vector3(); readonly handL = new THREE.Vector3();
  readonly eyes = [new THREE.Vector3(), new THREE.Vector3()]; readonly eyeDir = new THREE.Vector3(0, 0, 1);
  /** 0..1 levels that ease in and out */
  readonly gather = new Glide(5, 9); readonly swing = new Glide(26, 7); readonly slash = new Glide(26, 9); readonly awake = new Glide(1.3, 1.1); readonly rage = new Glide(1, 1); readonly limp = new Glide(14, 1.6); readonly eye = new Glide(9, 3); readonly drink = new Glide(5, 4); readonly guard = new Glide(10, 10);
  /** the blade is in his hand (it makes room for the flask) */ readonly armed = new Glide(17, 28); /** his life, goes out slowly */ readonly breath = new Glide(30, 1.5);
  /** game seconds since his roar began, and since the blow that killed him */ private roar = 99; private dying = 0;
  telegraph: Telegraph | null = null; teleTime = 0; drag = false; ready = false; bossAlive = true; playerAlive = true;
  private eyeLocal: THREE.Vector3[] = [new THREE.Vector3(.032, .1, .13), new THREE.Vector3(-.032, .1, .13)]; private head: THREE.Object3D | null = null; private steel: THREE.Object3D | null = null; private q = new THREE.Quaternion();
  private k: ICharacter | null = null; private o: ICharacter | null = null;

  constructor(private w: World) {
    const e = w.events; e.on('player:trail', x => { this.sword.trail = x.on; this.sword.heavy = x.kind === 'heavy'; }); e.on('boss:trail', x => { this.mace.trail = x.on; this.mace.heavy = x.kind === 'mace_slam'; if (x.on) this.telegraph = null; });
    e.on('boss:telegraph', x => { this.telegraph = x.attack; this.teleTime = 0; }); e.on('boss:drag', x => { this.drag = x.on; }); e.on('boss:stagger', () => { this.limp.v = 1; this.telegraph = null; this.mace.trail = this.drag = false; }); e.on('boss:rise', () => { this.awake.target = 1; });
    e.on('boss:death', () => { this.bossAlive = false; this.mace.trail = this.drag = false; this.telegraph = null; }); e.on('player:death', () => { this.playerAlive = false; this.sword.trail = false; }); e.on('player:drink', x => { this.drink.target = x.phase === 'start' ? 1 : 0; }); e.on('player:block', x => { this.guard.target = x.on ? 1 : 0; });
    e.on('boss:phase', x => { this.rage.target = x.phase === 2 ? 1 : 0; if (x.phase === 2) this.roar = 0; }); e.on('reset', () => this.reset());
  }
  reset() { this.sword.trail = this.mace.trail = this.drag = false; this.sword.fresh = this.mace.fresh = true; this.telegraph = null; this.bossAlive = this.playerAlive = true; this.rage.v = this.rage.target = this.limp.v = this.gather.v = 0; this.drink.target = this.guard.target = 0; this.breath.v = this.armed.v = 1; this.roar = 99; this.dying = 0; }

  private readonly glides = [this.gather, this.swing, this.slash, this.awake, this.rage, this.limp, this.eye, this.drink, this.guard, this.armed, this.breath];
  /** Finds the characters as soon as they exist. The eyes sit where the red glowing vertices of his helm are. */
  private bind() {
    this.k = this.w.player?.character ?? null; this.o = this.w.boss?.character ?? null; if (!this.o) return; this.head = this.o.bones.head ?? null; if (this.k) { this.swordShown.bind(this.k, .1, .92); this.steel = this.k.root.getObjectByName('Sword') ?? null; } this.maceShown.bind(this.o, .1, 1.15); const L = [0, 1].map(() => ({ p: new THREE.Vector3(), n: 0 })); if (!this.head) return; this.o.root.updateMatrixWorld(true); const inv = this.head.matrixWorld.clone().invert(), v = new THREE.Vector3();
    this.o.root.traverse(c => { const m = c as THREE.SkinnedMesh; if (!m.isMesh) return; const mats = Array.isArray(m.material) ? m.material : [m.material]; if (!mats.some(x => x?.userData?.glow === 'red' || /eye/i.test(x?.name ?? ''))) return; const n = m.geometry.attributes.position.count; for (let i = 0; i < n; i++) { m.getVertexPosition(i, v); v.applyMatrix4(m.matrixWorld).applyMatrix4(inv); const s = L[v.x > 0 ? 0 : 1]; s.p.add(v); s.n++; } });
    if (L[0].n && L[1].n) for (let i = 0; i < 2; i++) this.eyeLocal[i].copy(L[i].p.multiplyScalar(1 / L[i].n)); else this.eyeLocal.forEach((p, i) => p.set(i ? -.034 : .034, .085, .125));
  }

  update(dt: number, now = 0) {
    if (!this.k || !this.o || this.k !== this.w.player?.character || this.o !== this.w.boss?.character) this.bind(); const { k, o } = this; this.ready = !!(k && o); if (!k || !o) return;
    k.weapon(this.sword.seg); this.sword.update(dt); o.weapon(this.mace.seg); this.mace.update(dt); this.swordShown.update(this.sword.seg, now); this.maceShown.update(this.mace.seg, now); k.worldPos('spine_02', this.chest); this.feet.copy(k.root.position); o.worldPos('spine_02', this.bossChest); this.bossFeet.copy(o.root.position); o.worldPos('hand_l', this.handL);
    if (this.head) { const e = this.head.matrixWorld; for (let i = 0; i < 2; i++) this.eyes[i].copy(this.eyeLocal[i]).applyMatrix4(e); this.head.getWorldQuaternion(this.q); this.eyeDir.set(0, 0, 1).applyQuaternion(this.q); }
    const st = this.w.boss.state; if (this.w.flow !== 'intro' && this.w.flow !== 'title' && this.w.flow !== 'loading') this.awake.target = 1; else if (/dormant|kneel|wait/i.test(st)) this.awake.target = this.w.boss.gaze ?? 0; /* on the title he raises his helm and looks at you */ if (!this.bossAlive) { this.awake.target = 0; this.dying += dt; } this.roar += dt;
    if (this.telegraph) { this.teleTime += dt; if (this.teleTime > TELE[this.telegraph]) this.telegraph = null; }
    this.gather.target = this.telegraph ? 1 : 0; this.swing.target = this.mace.trail || this.drag ? 1 : 0; this.slash.target = this.sword.trail ? 1 : 0; this.limp.target = 0; this.eye.target = this.telegraph ? 1 : this.mace.trail ? .55 : 0; this.armed.target = this.steel?.visible === false ? 0 : 1; this.breath.target = this.playerAlive ? 1 : 0;
    for (let i = 0; i < this.glides.length; i++) this.glides[i].update(dt);
  }
  /** strength of the golden aura, about 0.3 (staggered) .. 1 (calm) .. 2.2 (heavy strike coming down). It goes out before the last of him has burnt */
  aura(): number { return this.awake.v * (1 + this.gather.v * .7 + this.swing.v * .55 + this.rage.v * .35 + this.fury() * .9) * (1 - this.limp.v * .8) * Math.max(0, 1 - 1.6 * dissolve.oswald.value); }
  /** 0..1 while he roars: it swells with the breath he draws, stands as long as his voice and breaks off with the blow on the floor (the times of his clip) */
  fury(): number { return smooth(0, .73, this.roar) * (1 - smooth(1.9, 2.5, this.roar)); }
  /** the light behind the slits of his helm, 0..1. It dies with him, but before he falls he lifts the helm once more and looks at the one who beat him */
  gaze(): number { return Math.max(this.awake.v, .6 * smooth(2.0, 2.6, this.dying) * (1 - smooth(3.2, 3.5, this.dying))); }
  /** the ghost light of the sword: gone while he drinks, and it goes out with him */
  ghost(): number { return this.armed.v * this.breath.v; }
}
