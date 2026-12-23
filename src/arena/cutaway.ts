/**
 * The open side of the stage. The camera keeps its distance to the knight even when he has a wall behind him: the lens then stands outside the room, and the
 * side of the room it looks through is not drawn. Out there is darkness. It swallows a side just before the lens gets there and lets it out again afterwards,
 * so nothing pops up or disappears, and the floor sinks into it.
 *
 * A side is an edge of `cameraHull`: four walls and the four oblique corners between them. The names of the dungeon's nodes tell the wall a thing belongs to
 * (_en _es _wn _ws _n _s). The corners are part of these nodes and are taken out at load, whole stones at a time. Floor and vault belong to no side and stay.
 * Only the feet of the vault have to go as well when somebody looks steeply down: the lens is up between them then.
 */
import * as THREE from 'three/webgpu';
import { Fn, If, Loop, cameraPosition, distance, dot, float, max, mix, positionGeometry, select, smoothstep, step, uniformArray, vec4 } from 'three/tsl';
import { CFG } from '../core/config';
import { clamp, smooth } from '../core/math';
import type { ArenaData } from '../core/types';
import { ORDER, sceneWorldPosition } from '../render/api';

/** A side is gone while the lens is beyond this line, metres inside the edge. Nothing that belongs to a side reaches further into the room: braziers .86, piers .8 */
const LINE = .9;
/** seconds in which a side falls into the dark and comes out of it, and how far the lens must be back in the room before it comes */
const FALL = .2, RISE = .35, BACK = .28;
/** A thing belongs to a corner if it lies this much further beyond the line of the corner than beyond that of the wall. The piers between the two stay with the wall */
const CORNER = .8;

/** Feet of the vault are what begins below the greatest height of the lens. The lowest ends at 4.75 m: while the lens is higher than `HIGH` it looks down so steeply that none of them can be in the picture, except right before it */
const TALL = CFG.camera.height + CFG.camera.distance * Math.sin(CFG.camera.pitchMax) + .2, HIGH = 4.4;

/** outward normal of the edge, its distance from the origin, and everything that is drawn there */
interface Side {
  readonly nx: number; readonly nz: number; readonly d: number; readonly parts: THREE.Group; readonly feet: THREE.Group;
  /** for the shader: normal, distance, and 0..1 = how dark, 2 = gone */
  readonly line: THREE.Vector4;
  gone: boolean; dark: number;
}
/** metres that a place lies outside the edge of a side */
const beyond = (s: Side, x: number, z: number): number => x * s.nx + z * s.nz - s.d;

export class Cutaway {
  private readonly walls: Side[] = []; private readonly corners: Side[] = []; private readonly sides: Side[];
  private readonly night: THREE.Mesh; private readonly last = new THREE.Vector3(1e9, 0, 0);

  /** `room`: the scene of the dungeon, its meshes are still without the looks of the game */
  constructor(room: THREE.Object3D, hull: ArenaData['cameraHull']) {
    hull.forEach((a, i) => {
      const b = hull[(i + 1) % hull.length], x = b[1] - a[1], z = a[0] - b[0], l = Math.hypot(x, z) * Math.sign(x * a[0] + z * a[1]), nx = x / l, nz = z / l, d = a[0] * nx + a[1] * nz;
      const parts = new THREE.Group(), feet = new THREE.Group();
      parts.name = `Side_${Math.round(nx)}_${Math.round(nz)}`;
      feet.name = parts.name.replace('Side', 'Feet');
      (Math.max(Math.abs(nx), Math.abs(nz)) > .95 ? this.walls : this.corners).push({ nx, nz, d, parts, feet, line: new THREE.Vector4(nx, nz, d, 0), gone: false, dark: 0 });
    });
    this.sides = [...this.walls, ...this.corners];
    for (const o of [...room.children]) {
      const wall = this.wallOf(o.name);
      if (!(o as THREE.Mesh).isMesh) wall?.parts.add(o);
      else if (wall) this.share(o as THREE.Mesh, wall);
      else if (/_vault$/.test(o.name)) this.feet(o as THREE.Mesh);
    }
    for (const s of this.sides) room.add(s.parts, s.feet);
    room.add(this.night = darkness(this.sides.map(s => s.line), this.walls.length));
  }

  /** Call before a frame is drawn. `whole`: a staged shot, those always show the entire room */
  update(lens: THREE.Vector3, whole: boolean, dt: number): void {
    const jump = lens.distanceTo(this.last) > 2;
    let open = false;
    for (const s of this.sides) {
      const at = beyond(s, lens.x, lens.z), out = jump || !dt ? 0 : Math.max(0, at - beyond(s, this.last.x, this.last.z)) / dt;
      s.gone = !whole && at > (s.gone && !jump ? -LINE - BACK : -LINE);
      // it begins to fall as early as needed to be dark when the lens arrives
      if (s.gone) s.dark = 1; else if (whole || jump) s.dark = 0; else s.dark = clamp(s.dark + (at + out * FALL > -LINE ? dt / FALL : -dt / RISE), 0, 1);
      s.line.w = s.gone ? 2 : smooth(s.dark);
      s.parts.visible = !s.gone;
      s.feet.visible = !s.gone || lens.y < HIGH;
      open ||= s.dark > 0;
    }
    this.night.visible = open;
    this.last.copy(lens);
  }

  /** How far a place on the wall has sunk into the dark: 0 = not at all, 1 = its side is not drawn */
  darkAt(x: number, z: number): number {
    const s = this.sideAt(x, z, this.wallAt(x, z));
    return beyond(s, x, z) > -LINE ? Math.min(1, s.line.w) : 0;
  }

  private wallOf(name: string): Side | undefined {
    const found = /_(?:([ew])[ns]|([ns]))$/.exec(name), c = name === 'Gate' || name === 'Portcullis' ? 'n' : found?.[1] ?? found?.[2];
    return c ? this.walls.find(w => (c === 'e' ? w.nx : c === 'w' ? -w.nx : c === 'n' ? -w.nz : w.nz) > .95) : undefined;
  }

  /** a wall, or the corner next to it that owns this place */
  private sideAt(x: number, z: number, wall: Side, margin = CORNER): Side {
    let best = wall, most = beyond(wall, x, z) + margin;
    for (const c of this.corners) {
      const b = beyond(c, x, z);
      if (b > most && c.nx * wall.nx + c.nz * wall.nz > 0) { best = c; most = b; }
    }
    return best;
  }

  /** the wall a place is nearest to, or furthest behind */
  private wallAt(x: number, z: number): Side {
    let wall = this.walls[0];
    for (const w of this.walls) if (beyond(w, x, z) > beyond(wall, x, z)) wall = w;
    return wall;
  }

  /** gives a mesh to its wall, but the pieces of it that stand in a corner to that corner */
  private share(mesh: THREE.Mesh, wall: Side): void {
    const P = places(mesh), n = P.length / 3, cage = /^(iron|bone)/.test(mesh.name);
    // what hangs under the vault in front of a corner is a cage with its dead, that must not be torn apart
    const side = (x: number, y: number, z: number): Side => this.sideAt(x, z, wall, cage && y > 4.5 ? 0 : CORNER);
    let mixed = false;
    for (let i = 0; i < n && !mixed; i++) mixed = side(P[i * 3], P[i * 3 + 1], P[i * 3 + 2]) !== wall;
    if (!mixed) { wall.parts.add(mesh); return; }
    const index = mesh.geometry.index!.array, piece = pieces(P, index), owner = new Map<number, THREE.Object3D>();
    for (const [k, b] of boxes(P, piece)) {
      b.getCenter(v);
      owner.set(k, side(v.x, v.y, v.z).parts);
    }
    split(mesh, index, t => owner.get(piece[index[t]])!);
  }

  /** takes the feet of the ribs and the fields over the walls out of the vault. Its shell is one piece and is cut where it comes down */
  private feet(mesh: THREE.Mesh): void {
    const P = places(mesh), index = mesh.geometry.index!.array, piece = pieces(P, index), rest = mesh.parent!, one = new THREE.Box3();
    const at = (b: THREE.Box3): THREE.Object3D => {
      b.getCenter(v);
      const s = this.sideAt(v.x, v.z, this.wallAt(v.x, v.z));
      return b.min.y < TALL && beyond(s, v.x, v.z) > -LINE ? s.feet : rest;
    };
    const owner = new Map<number, THREE.Object3D | null>();
    let low = false;
    for (const [k, b] of boxes(P, piece)) {
      const shell = Math.min(b.max.x - b.min.x, b.max.z - b.min.z) > 12;
      owner.set(k, shell ? null : at(b));
      low ||= b.min.y < TALL;
    }
    if (low) split(mesh, index, t => owner.get(piece[index[t]]) ?? at(one.makeEmpty().expandByPoint(v.fromArray(P, index[t] * 3)).expandByPoint(v.fromArray(P, index[t + 1] * 3)).expandByPoint(v.fromArray(P, index[t + 2] * 3))));
  }
}

const v = new THREE.Vector3();
/** the vertices of a mesh in the room */
function places(mesh: THREE.Mesh): Float32Array {
  const p = mesh.geometry.attributes.position, out = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld).toArray(out, i * 3);
  return out;
}

/** For every vertex a number that stands for the connected piece it belongs to: a stone, a candle, a cage. Vertices at the same place are one, the exporter doubles them along seams */
function pieces(P: Float32Array, index: ArrayLike<number>): Int32Array {
  const up = new Int32Array(P.length / 3), known = new Map<number, number>(), grid = (x: number): number => Math.round(x * 512) + 32768;
  const top = (i: number): number => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; };
  for (let i = 0; i < up.length; i++) {
    const key = (grid(P[i * 3]) * 65536 + grid(P[i * 3 + 1])) * 65536 + grid(P[i * 3 + 2]), first = known.get(key);
    if (first === undefined) known.set(key, i);
    up[i] = first ?? i;
  }
  for (let t = 0; t < index.length; t += 3) {
    const a = top(index[t]);
    up[top(index[t + 1])] = a;
    up[top(index[t + 2])] = a;
  }
  for (let i = 0; i < up.length; i++) up[i] = top(i);
  return up;
}

const boxes = (P: Float32Array, piece: Int32Array): Map<number, THREE.Box3> => {
  const box = new Map<number, THREE.Box3>();
  for (let i = 0; i < piece.length; i++) {
    let b = box.get(piece[i]);
    if (!b) box.set(piece[i], b = new THREE.Box3());
    b.expandByPoint(v.fromArray(P, i * 3));
  }
  return box;
};

/** Takes a mesh apart, `owner` says where the triangle that begins at this index goes. The parts share their vertices */
function split(mesh: THREE.Mesh, index: ArrayLike<number>, owner: (t: number) => THREE.Object3D): void {
  const lists = new Map<THREE.Object3D, number[]>();
  for (let t = 0; t < index.length; t += 3) {
    const o = owner(t);
    let l = lists.get(o);
    if (!l) lists.set(o, l = []);
    l.push(index[t], index[t + 1], index[t + 2]);
  }
  mesh.removeFromParent();
  for (const [parent, l] of lists) {
    const part = mesh.clone(false), g = part.geometry = new THREE.BufferGeometry();
    for (const k in mesh.geometry.attributes) g.setAttribute(k, mesh.geometry.attributes[k]);
    g.setIndex(l);
    bound(g, l);
    parent.add(part);
  }
}

/** sphere around the vertices that are really used, otherwise a part would only be culled together with the whole wall */
function bound(g: THREE.BufferGeometry, index: number[]): void {
  const p = g.attributes.position, box = g.boundingBox = new THREE.Box3(), ball = g.boundingSphere = new THREE.Sphere();
  for (const i of index) box.expandByPoint(v.fromBufferAttribute(p, i));
  box.getBoundingSphere(ball);
}

/**
 * The darkness is a layer over the finished picture, both looks draw such things last. It goes by the place of what is seen there, `lines` are those of the sides:
 * the floor sinks into it along an open side, what belongs to a falling side turns black altogether, and so does the emptiness outside.
 */
function darkness(lines: THREE.Vector4[], walls: number): THREE.Mesh {
  const line: any = uniformArray(lines, 'vec4'), m = new THREE.MeshBasicNodeMaterial({ color: 0, side: THREE.BackSide, transparent: true, depthTest: false, depthWrite: false, fog: false });
  m.positionNode = positionGeometry.add(cameraPosition);                // a small box round the lens: covers every pixel once
  m.opacityNode = Fn(() => {
    const P: any = sceneWorldPosition.toVar(), low: any = smoothstep(.16, .06, P.y).toVar(), empty: any = distance(P, cameraPosition).greaterThan(60).toVar();
    const dark: any = float(0).toVar(), most: any = float(-1e3).toVar(), own: any = vec4(0).toVar();
    Loop(lines.length, ({ i }: any) => {
      const s: any = line.element(i).toVar(), b: any = dot(P.xz, s.xy).sub(s.z).toVar(), claim: any = b.sub(select(i.lessThan(walls), float(0), float(CORNER))).toVar();
      // the ends of the neighbouring walls and of the vault stand further out than any fighter gets
      dark.assign(max(dark, s.w.min(1).mul(select(empty, float(1), mix(smoothstep(.15, 1.05, b), smoothstep(-.55, .95, b), low)))));
      If(claim.greaterThan(most), () => { most.assign(claim); own.assign(vec4(b, s.w, 0, 0)); });
    });
    // of a side that is gone nothing is left to darken, whoever stands there now is a fighter
    return max(dark, select(own.y.lessThan(1.5), own.y.mul(low.oneMinus()).mul(step(-LINE, own.x)), float(0)));
  })();
  const o = new THREE.Mesh(new THREE.BoxGeometry(2, 2, 2), m);
  o.name = m.name = 'dark';
  o.renderOrder = ORDER.mist + 1;                                       // over the floor with its decals and its mist, under fire, smoke and sparks
  o.frustumCulled = false;
  return o;
}
