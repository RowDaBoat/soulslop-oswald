/** A body: clips, procedural layer, weapon, cloth, and the two ways of showing them. Knows nothing about rules. */
import * as THREE from 'three/webgpu';
import type { Frame, ICharacter, Segment, StyleName, World } from '../core/types';
import { Animator, type AnimatorTuning } from './animator';
import type { Clip } from './clips';
import { attachRigid, findWeapon, type WeaponSocket } from './model';
import { Procedural, type BodyTuning, type Stand } from './procedural';
import { len2, wrapPi, type Arr } from './qmath';
import { Rig } from './rig';
import { Cloth } from './cloth';
import { Colliders } from './colliders';
import { Rider } from './rider';

export interface CharacterTuning extends BodyTuning, AnimatorTuning {}
export const TUNING: Record<'knight' | 'oswald', CharacterTuning> = {
  knight: { agility: 20, settle: 17, pivot: 13, swing: 18, shove: 4.5, stepTime: .25, glide: 17, clear: .05, footfall: .010, lean: 1, torso: 2.5, give: 3, buckle: 1 },
  oswald: { agility: 9, settle: 17, pivot: 8, swing: 10, shove: 2.5, stepTime: .42, glide: 8, clear: .12, footfall: .022, lean: 1.6, torso: 1.7, give: 1.15, buckle: .1 },
};
/** Retro look, poses per second: as a rule; while a weapon is live, because the arc is drawn where the weapon really is and a stroke is over in seven pictures; and while he only stands and breathes, so that the lines of his armour rest */
const POSES = { rule: 14, live: 40, rest: 8 } as const;
/** seconds he has to stand quietly before he counts as resting */
const REST = .5;

export class Character implements ICharacter {
  readonly root = new THREE.Group(); readonly bones: Record<string, THREE.Bone> = {};
  readonly animator: Animator; readonly rig: Rig; readonly body: Procedural;
  readonly rootMotion = new THREE.Vector3(); rootMotionScale = 1;
  /** heading change of the last update that a clip took with its root bone. Already removed from the pose; apply it only if nobody else turns the root */
  rootYaw = 0;
  /** attachments: the simulated cloth, moved after the pose is final, what hangs from the belt first */
  readonly arms: WeaponSocket; readonly attachments: Cloth[] = []; readonly colliders: Colliders | null = null; private readonly riders: Rider[] = [];
  style: StyleName = 'souls';

  private readonly flask: THREE.Object3D | null; private readonly flaskSize = new THREE.Vector3(1, 1, 1); private drinks = false;
  /** While the game loads the flask is only tiny, not invisible: three compiles nothing for invisible things, and the first potion would stop the picture */
  private warming: boolean;
  private readonly at: Stand = { x: 0, y: 0, z: 0, yaw: 0, yawRate: 0, scale: 1, goX: 0, goZ: 0, cut: false };
  /** the pose that retro shows, for how long it has been shown, and for how long he has been standing quietly (seconds on the screen: slow motion has as many poses as the rest) */
  private readonly heldQ: Arr; private readonly heldP: Arr; private hold = 0; private quiet = 0; private seen = 0; private fresh = true; private frozen = false;
  /** when in each clip a weapon or a parrying shield is live: from, to, from, to ... */
  private readonly strokes = new Map<string, number[]>();
  private stamp = -1; private shown = 0; private bare = false; private first = true; private lastX = 0; private lastZ = 0;

  constructor(readonly id: 'knight' | 'oswald', readonly scene: THREE.Object3D, rig: Rig, readonly clips: Map<string, Clip>, readonly scale: number, private readonly world: Partial<Pick<World, 'flow'>> = {}, tune: CharacterTuning = TUNING[id]) {
    this.rig = rig; this.root.name = id; rig.nodes.forEach((b, i) => { this.bones[rig.names[i]] = b; });
    this.arms = findWeapon(rig, scene, id === 'knight' ? 'Sword' : 'Mace'); attachRigid(rig, scene, 'Shield', rig.idx('shield_l'));
    this.flask = attachRigid(rig, scene, 'Flask', rig.idx('weapon_r')); if (this.flask) this.flaskSize.copy(this.flask.scale); this.warming = world.flow === 'loading'; this.showFlask(false);
    this.root.add(scene); this.root.scale.setScalar(scale); this.at.scale = scale;
    this.animator = new Animator(rig, clips, scale, tune); this.body = new Procedural(rig, this.animator, tune, this.arms);
    this.animator.onFlinch = (dir, strength) => {
      const c = Math.cos(this.root.rotation.y), s = Math.sin(this.root.rotation.y); this.body.hit(dir.x * c - dir.z * s, dir.y, dir.x * s + dir.z * c, strength); this.body.effort = Math.min(1, this.body.effort + .12 * strength);
    };
    this.heldQ = Float64Array.from(rig.q); this.heldP = Float64Array.from(rig.p);
    for (const c of clips.values()) { let open = 0; const t: number[] = []; for (const e of c.events) if (/^(trail|hit|parry)_on$/.test(e.n)) { if (open++ === 0) t.push(e.t); } else if (/^(trail|hit|parry)_off$/.test(e.n) && --open === 0) t.push(e.t); if (t.length) this.strokes.set(c.name, t); }
    this.colliders = this.dress(); if (this.colliders) this.hang(this.colliders);
  }

  /** hands every Cloth_* grid of the model to the solver */
  private dress(): Colliders | null {
    const sources: THREE.Mesh[] = []; this.scene.traverse(o => { if ((o as THREE.Mesh).isMesh && o.name.startsWith('Cloth_')) sources.push(o as THREE.Mesh); });
    if (!sources.length) return null; const body = new Colliders(this.rig, this.scene);
    const cloths: Cloth[] = []; for (const s of sources) try { const c = new Cloth(this.rig, body, this.scene, s, this.scale, cloths.length + (this.id === 'knight' ? 1 : 20)); s.removeFromParent(); this.scene.add(c.mesh); cloths.push(c); } catch (e) { console.warn(`[characters] ${this.id}: ${(e as Error).message}. It stays skinned`); }
    body.done(); cloths.sort((a, b) => Number(b.belt) - Number(a.belt)); const skirt = cloths.find(c => c.belt && c.behind); // what hangs from the belt moves first: the cape lies on it
    for (const c of cloths) { if (skirt && !c.belt) c.over(skirt); this.attachments.push(c); }
    // worn cloth that lies on the cape: a skinned mesh below a group Cloth_* (the knight's mantle)
    const cape = cloths.find(c => !c.belt); if (cape) this.scene.traverse(o => { const m = o as THREE.SkinnedMesh, g = o.parent; if (m.isSkinnedMesh && g && !(g as THREE.Mesh).isMesh && g.name.startsWith('Cloth_')) { const [from, to] = (g.userData.free as number[] | undefined) ?? [1.395, 1.345]; this.riders.push(new Rider(this.rig, this.scene, m, cape, from, to)); } });
    return cloths.length ? body : null;
  }
  /** puts the simulated cloth into the picture, then what lies on it */
  private drape(at: Stand): void {
    for (let i = 0; i < this.attachments.length; i++) this.attachments[i].draw(at); for (let i = 0; i < this.riders.length; i++) this.riders[i].draw();
  }
  /** Lets the cloth come to rest in the poses in which a fight begins. That takes as long as three pictures: done here once, a new try does not have to wait for it */
  private hang(body: Colliders): void {
    const a = this.animator; for (const pose of ['idle', 'kneel']) {
      if (!this.clips.has(pose)) continue; a.reset(); if (pose !== 'idle') { a.play(pose, { fade: 0 }); a.sample(); }
      this.body.pose(0, this.at); body.update(this.at, true); for (const c of this.attachments) c.keep(this.at);
    }
    this.reset();
  }

  update(f: Frame): void {
    const dt = Math.max(0, f.dt), a = this.animator, at = this.at, r = this.rig; this.bare = f.probe === true;
    this.locate(dt); if (this.warming && this.world.flow !== 'loading') { this.warming = false; this.showFlask(this.drinks); }
    const calls = a.changes; a.advance(dt); // clips that gameplay started since the last update
    const k = this.scale * this.rootMotionScale, cs = Math.cos(at.yaw), sn = Math.sin(at.yaw);
    this.rootMotion.set((a.moveX * cs + a.moveZ * sn) * k, 0, (a.moveZ * cs - a.moveX * sn) * k); this.rootYaw = a.moveYaw;
    a.sample();
    if (this.bare) { this.body.pose(0, at, true); this.stamp = a.clock; return; }
    if (a.changes !== this.shown) { this.shown = a.changes; if (a.clip) this.body.effort = Math.min(1, this.body.effort + .16); }
    this.body.alive = a.clip === 'death' ? Math.max(0, this.body.alive - dt * 4) : Math.min(1, this.body.alive + dt * 6);
    this.body.pose(dt, at); this.stamp = a.clock; this.body.announce();

    // What is shown. Souls: the exact pose. Retro: the same pose, held for a fraction of a second. A new clip and both ends of a hit-stop
    // are shown at once, so that the look stays snappy and the frozen picture is the moment of contact.
    let q = r.q, p = r.p, draw = true;
    if (this.style === 'retro') {
      const pose = 1 / this.rate(f.realDt), frozen = dt === 0; if (!frozen) this.hold += f.realDt; draw = this.fresh || frozen !== this.frozen || this.hold >= pose || calls !== this.seen; this.frozen = frozen;
      if (draw) { this.hold = this.hold >= pose ? this.hold % pose : 0; this.heldQ.set(r.q); this.heldP.set(r.p); this.fresh = false; this.seen = calls; }
      q = this.heldQ; p = this.heldP;
    }
    r.write(q, p); this.root.updateMatrixWorld(true); if (f.blind) { this.first = true; return; } // nobody will see it: the cloth settles anew when somebody looks again
    if (this.colliders && (dt > 0 || this.first)) this.colliders.update(at, this.first || at.cut);
    for (let i = 0; i < this.attachments.length; i++) { const c = this.attachments[i]; if (this.first) c.settle(at); if (dt > 0) c.step(dt, at); }
    if (this.first) for (const r of this.riders) r.forget(); if (draw) this.drape(at); this.first = false;
  }

  /** poses per second that retro shows at the moment */
  private rate(dt: number): number {
    const a = this.animator, clip = a.clip, up = a.upperClip, live = clip ? this.strokes.get(clip) : undefined; if (live) { const t = a.clipTime; for (let i = 0; i < live.length; i += 2) if (t >= live[i] && t < live[i + 1]) return POSES.live; }
    const still = (clip ? this.clips.get(clip)!.loop : a.moving < .02) && (!up || this.clips.get(up)!.loop) && Math.abs(this.at.yawRate) < .1 && this.body.calm; this.quiet = still ? this.quiet + dt : 0; return this.quiet > REST ? POSES.rest : POSES.rule;
  }
  /** The next picture shows the exact pose: weapon, flash and wound have to meet. Rules call it at a contact, after the update of that step; in the middle of one, or before the first, the coming picture is a new pose anyway */
  showNow(): void {
    if (this.style !== 'retro') return; if (this.first || this.stamp !== this.animator.clock) { this.fresh = true; return; }
    const r = this.rig; this.hold = 0; this.heldQ.set(r.q); this.heldP.set(r.p); r.write(r.q, r.p); this.root.updateMatrixWorld(true); this.drape(this.at);
  }

  /** reads the root transform. The speeds ignore cuts */
  private locate(dt: number): void {
    const at = this.at, yaw = this.root.rotation.y, d = wrapPi(yaw - at.yaw), p = this.root.position, x = p.x - this.lastX, z = p.z - this.lastZ, cs = Math.cos(yaw), sn = Math.sin(yaw);
    at.yawRate = dt > 1e-6 && Math.abs(d) < 1.2 ? d / dt : 0; at.yaw = yaw; at.x = p.x; at.y = p.y; at.z = p.z; this.lastX = p.x; this.lastZ = p.z;
    // nobody walks 20 m/s: that was a jump cut
    at.cut = len2(x, z) > Math.max(.8 * this.scale, 20 * dt * Math.sqrt(this.scale)) || Math.abs(d) > 2.2; if (at.cut) this.body.releaseFeet();
    const k = dt > 1e-6 && !at.cut ? 1 / (dt * this.scale) : 0; at.goX = (x * cs - z * sn) * k; at.goZ = (x * sn + z * cs) * k;
  }
  /** brings the pose up to date when somebody asks in the middle of an update (clip event callbacks). Leaves no trace: the update goes on as if nobody had asked */
  private ensure(): void {
    if (this.stamp === this.animator.clock) return;
    this.animator.sample(true); this.body.pose(0, this.at, this.bare); this.stamp = this.animator.clock;
  }
  private toWorld(x: number, y: number, z: number, out: THREE.Vector3): THREE.Vector3 {
    const p = this.root.position, yaw = this.root.rotation.y, c = Math.cos(yaw), s = Math.sin(yaw), k = this.scale; return out.set(p.x + (x * c + z * s) * k, p.y + y * k, p.z + (z * c - x * s) * k);
  }

  weapon(out: Segment): Segment {
    this.ensure(); const w = this.arms, r = this.rig;
    r.point(w.bone, w.base, 0, V, 0); this.toWorld(V[0], V[1], V[2], out.base); r.point(w.bone, w.tip, 0, V, 0); this.toWorld(V[0], V[1], V[2], out.tip); return out;
  }
  worldPos(bone: string, out: THREE.Vector3): THREE.Vector3 {
    const i = this.rig.idx(bone);
    if (i >= 0) { this.ensure(); const m = this.rig.mp; return this.toWorld(m[i * 3], m[i * 3 + 1], m[i * 3 + 2], out); }
    const o = this.root.getObjectByName(bone); return o ? o.getWorldPosition(out) : out.copy(this.root.position);
  }
  showFlask(on: boolean): void {
    this.drinks = on; const o = this.flask; if (!o) return; o.visible = on || this.warming; o.scale.copy(this.flaskSize).multiplyScalar(on ? 1 : 1e-4); if (this.arms.node) this.arms.node.visible = !on;
  }
  lookAt(p: THREE.Vector3 | null, weight = 1): void { const b = this.body; if (p) { b.look[0] = p.x; b.look[1] = p.y; b.look[2] = p.z; } b.lookWeight = p ? Math.min(1, Math.max(0, weight)) : 0; }
  setStyle(s: StyleName): void { if (s === this.style) return; this.style = s; this.fresh = true; this.hold = 0; }
  reset(): void {
    this.animator.reset(); this.body.reset(); this.rootMotion.set(0, 0, 0); this.rootMotionScale = 1; this.rootYaw = 0; this.first = this.fresh = true; this.quiet = 0; this.stamp = -1; this.showFlask(false);
    this.at.yaw = this.root.rotation.y; this.lastX = this.root.position.x; this.lastZ = this.root.position.z;
  }
}
const V: Arr = new Float64Array(3);
