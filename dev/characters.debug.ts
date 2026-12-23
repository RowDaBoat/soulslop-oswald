/** Wireframe overlays for the character stage: helper bones, weapon segment, cloth colliders, cloth grid, feet. */
import * as THREE from 'three/webgpu';
import type { Character } from '../src/characters';

const MAX = 60000;
export class DebugView {
  show: Record<string, boolean> = {};
  private readonly pos = new Float32Array(MAX * 3); private readonly col = new Float32Array(MAX * 3); private n = 0;
  private readonly geo = new THREE.BufferGeometry(); private readonly lines: THREE.LineSegments;
  constructor(scene: THREE.Scene, private readonly chars: Character[]) {
    this.geo.setAttribute('position', new THREE.BufferAttribute(this.pos, 3)); this.geo.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    this.lines = new THREE.LineSegments(this.geo, new THREE.LineBasicNodeMaterial({ vertexColors: true, depthTest: false, transparent: true, toneMapped: false } as any)); this.lines.frustumCulled = false; this.lines.renderOrder = 999; scene.add(this.lines);
  }
  line(a: THREE.Vector3, b: THREE.Vector3, c: THREE.Color): void { if (this.n + 2 > MAX) return; a.toArray(this.pos, this.n * 3); c.toArray(this.col, this.n * 3); this.n++; b.toArray(this.pos, this.n * 3); c.toArray(this.col, this.n * 3); this.n++; }
  update(): void {
    this.n = 0; for (const c of this.chars) {
      if (this.show.weapon) { c.weapon(seg); this.line(seg.base, seg.tip, YEL); for (const p of [seg.base, seg.tip]) this.cross(p, .06 * c.scale, YEL); }
      if (this.show.bones) for (let i = 0; i < c.rig.n; i++) { const p = c.rig.parent[i]; if (p >= 0 && !/pauldron|couter|poleyn|tasset/.test(c.rig.names[i])) this.line(c.rig.nodes[p].getWorldPosition(A), c.rig.nodes[i].getWorldPosition(B), WHI); }
      if (this.show.helpers) for (const n of c.rig.names) if (/pauldron|couter|poleyn|tasset/.test(n)) { const b = c.bones[n]; b.getWorldPosition(A); for (let k = 0; k < 3; k++) { B.setFromMatrixColumn(b.matrixWorld, k).normalize().multiplyScalar(.14 * c.scale).add(A); this.line(A, B, AXES[k]); } }
      if (this.show.feet) for (const s of ['l', 'r']) { c.bones['ball_' + s].getWorldPosition(A); A.y = .01; this.ring(A, .09 * c.scale, c.body.footState()[s === 'l' ? 0 : 1].mode === 'locked' ? GRE : c.body.footState()[s === 'l' ? 0 : 1].mode === 'step' ? YEL : RED); }
      for (const a of c.attachments) (a as any).debug?.(this); c.colliders?.debug(this);
    }
    this.geo.setDrawRange(0, this.n); this.geo.attributes.position.needsUpdate = this.geo.attributes.color.needsUpdate = true; this.lines.visible = this.n > 0;
  }
  cross(p: THREE.Vector3, r: number, c: THREE.Color): void { for (let k = 0; k < 3; k++) { A.copy(p); B.copy(p); A.setComponent(k, p.getComponent(k) - r); B.setComponent(k, p.getComponent(k) + r); this.line(A, B, c); } }
  ring(p: THREE.Vector3, r: number, c: THREE.Color, u = X, v = Z): void { for (let i = 0; i < 20; i++) { const a = i / 20 * 6.2832, b = (i + 1) / 20 * 6.2832; A2.copy(p).addScaledVector(u, Math.cos(a) * r).addScaledVector(v, Math.sin(a) * r); B2.copy(p).addScaledVector(u, Math.cos(b) * r).addScaledVector(v, Math.sin(b) * r); this.line(A2, B2, c); } }
}
const seg = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, A = new THREE.Vector3(), B = new THREE.Vector3(), A2 = new THREE.Vector3(), B2 = new THREE.Vector3(), X = new THREE.Vector3(1, 0, 0), Z = new THREE.Vector3(0, 0, 1);
const col = (r: number, g: number, b: number) => new THREE.Color(r, g, b); export const YEL = col(1, .8, .1), WHI = col(.8, .85, 1), GRE = col(.2, 1, .3), RED = col(1, .25, .2), CYA = col(.2, .8, 1), AXES = [col(1, .2, .2), col(.3, 1, .3), col(.3, .5, 1)];
