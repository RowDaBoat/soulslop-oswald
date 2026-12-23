/**
 * The skeleton as flat arrays: rest pose, the pose being built this frame (local), and its forward kinematics in character space
 * (metres at human scale, Y up, facing +Z, origin on the floor between the feet).
 * Bones are stored depth first, so parents come before children and the subtree of bone i is the range i .. end[i].
 */
import * as THREE from 'three/webgpu';
import { qCopy, qInvMul, qMul, vRot, type Arr } from './qmath';

const BONE_NAME = /^(root|pelvis|spine_0\d|neck_01|head|(clavicle|upperarm|lowerarm|hand|thigh|calf|foot|ball|pauldron|couter|poleyn|tasset_f|tasset_b|weapon|shield)_[lr]|(thumb|index|middle|ring|pinky)_0\d_[lr])$/;

export class Rig {
  readonly names: string[] = [];
  readonly nodes: THREE.Bone[] = [];
  readonly parent: Int16Array;
  /** one past the last bone of the subtree */
  readonly end: Int16Array;
  readonly n: number;
  /** rest pose, local and in character space */
  readonly restQ: Arr; readonly restP: Arr; readonly restMQ: Arr; readonly restMP: Arr;
  /** this frame's pose, local */
  readonly q: Arr; readonly p: Arr;
  /** this frame's pose in character space, valid after fk() */
  readonly mq: Arr; readonly mp: Arr;
  /** transform of everything above the root bone (armature object), constant */
  private readonly baseQ: Arr = new Float64Array(4); private readonly baseP: Arr = new Float64Array(3);
  /** metres per unit of the bones' local offsets */
  readonly unit: number;
  private readonly byName = new Map<string, number>();

  constructor(readonly root: THREE.Object3D) {
    let top: THREE.Object3D | null = null;
    root.traverse(o => { if (!top && o.name === 'root') top = o; });
    if (!top) throw new Error('character has no bone called "root"');
    const parents: number[] = [], ends: number[] = [];
    const walk = (o: THREE.Object3D, par: number) => {
      if (!(o as THREE.Bone).isBone && !BONE_NAME.test(o.name)) return;
      const i = this.nodes.length; this.nodes.push(o as THREE.Bone); this.names.push(o.name); parents.push(par); ends.push(0); this.byName.set(o.name, i);
      for (const c of o.children) walk(c, i);
      ends[i] = this.nodes.length;
    };
    walk(top, -1);
    const n = this.n = this.nodes.length; this.parent = Int16Array.from(parents); this.end = Int16Array.from(ends);

    root.updateWorldMatrix(true, true);
    const m = new THREE.Matrix4().copy(root.matrixWorld).invert().multiply((top as THREE.Object3D).parent!.matrixWorld);
    const P = new THREE.Vector3(), Q = new THREE.Quaternion(), S = new THREE.Vector3(); m.decompose(P, Q, S);
    P.toArray(this.baseP); Q.toArray(this.baseQ); this.unit = S.x;

    this.restQ = new Float64Array(n * 4); this.restP = new Float64Array(n * 3); this.restMQ = new Float64Array(n * 4); this.restMP = new Float64Array(n * 3);
    this.q = new Float64Array(n * 4); this.p = new Float64Array(n * 3); this.mq = new Float64Array(n * 4); this.mp = new Float64Array(n * 3);
    this.nodes.forEach((b, i) => { b.quaternion.toArray(this.restQ, i * 4); b.position.toArray(this.restP, i * 3); });
    this.toRest(); this.fk(); this.restMQ.set(this.mq); this.restMP.set(this.mp);
  }

  /** index of a bone, -1 when the model does not have it */
  idx(name: string): number { return this.byName.get(name) ?? -1; }
  need(name: string): number { const i = this.idx(name); if (i < 0) throw new Error(`character has no bone called "${name}"`); return i; }

  toRest(): void { this.q.set(this.restQ); this.p.set(this.restP); }

  /** local pose -> character space, for the bones from .. to-1 (their parents must be up to date) */
  fk(from = 0, to = this.n): void {
    const { parent, q, p, mq, mp, unit } = this;
    for (let i = from; i < to; i++) {
      const par = parent[i], Q = par < 0 ? this.baseQ : mq, P = par < 0 ? this.baseP : mp, a = par < 0 ? 0 : par * 4, b = par < 0 ? 0 : par * 3, c = i * 4, d = i * 3;
      const qx = Q[a], qy = Q[a + 1], qz = Q[a + 2], qw = Q[a + 3], lx = q[c], ly = q[c + 1], lz = q[c + 2], lw = q[c + 3];
      mq[c] = qw * lx + qx * lw + qy * lz - qz * ly;
      mq[c + 1] = qw * ly - qx * lz + qy * lw + qz * lx;
      mq[c + 2] = qw * lz + qx * ly - qy * lx + qz * lw;
      mq[c + 3] = qw * lw - qx * lx - qy * ly - qz * lz;
      const x = p[d] * unit, y = p[d + 1] * unit, z = p[d + 2] * unit, tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
      mp[d] = P[b] + x + qw * tx + qy * tz - qz * ty;
      mp[d + 1] = P[b + 1] + y + qw * ty + qz * tx - qx * tz;
      mp[d + 2] = P[b + 2] + z + qw * tz + qx * ty - qy * tx;
    }
  }
  fkSubtree(i: number): void { this.fk(i, this.end[i]); }

  /** turns bone i by the character-space rotation dq (pre-multiplied) and refreshes everything below it */
  turn(i: number, dq: Arr, j: number): void {
    qMul(TMP, 0, dq, j, this.mq, i * 4); this.setModelRotation(i, TMP, 0); this.fkSubtree(i);
  }
  /** gives bone i the character-space orientation src. Children are not refreshed */
  setModelRotation(i: number, src: Arr, j: number): void {
    const par = this.parent[i];
    qInvMul(this.q, i * 4, par < 0 ? this.baseQ : this.mq, par < 0 ? 0 : par * 4, src, j);
    qCopy(this.mq, i * 4, src, j);
  }
  /** offset given in the bone's own frame -> character space */
  point(i: number, off: Arr, j: number, out: Arr, k: number): void {
    vRot(out, k, this.mq, i * 4, off, j); out[k] += this.mp[i * 3]; out[k + 1] += this.mp[i * 3 + 1]; out[k + 2] += this.mp[i * 3 + 2];
  }

  /** hands a local pose to the scene graph. Writes the fields directly: the Euler angles of bones are never used, so they are not kept in sync */
  write(q: Arr, p: Arr): void {
    for (let i = 0, a = 0, b = 0; i < this.n; i++, a += 4, b += 3) {
      const n = this.nodes[i], r = n.quaternion as unknown as { _x: number; _y: number; _z: number; _w: number };
      r._x = q[a]; r._y = q[a + 1]; r._z = q[a + 2]; r._w = q[a + 3];
      n.position.x = p[b]; n.position.y = p[b + 1]; n.position.z = p[b + 2];
    }
  }
}
const TMP: Arr = new Float64Array(4);
