/** Building blocks of the retro effects: sparks, embers, dust, coins, and the big pictures that carry a blow. */
import * as THREE from 'three/webgpu';
import { retroSize } from '../../render/api';
import type { Ramp, Strip } from '../core/assets';
import type { Ctx } from '../core/ctx';
import { randCone, randDir, Rng } from '../core/util';
import type { Sprite, Sprites } from './sprites';

export const UP = new THREE.Vector3(0, 1, 0);
export const V = (): THREE.Vector3 => new THREE.Vector3();
export const TAU = Math.PI * 2;

export class Kit {
  readonly r = new Rng(77);
  readonly R: Record<string, Ramp>;
  private readonly d = V(); private readonly f = V();
  constructor(readonly ctx: Ctx, readonly s: Sprites) { this.R = s.ramp; }

  /** width of a console pixel in metres at this place, or a little in front of it: pictures are drawn nearer to the lens than they are (`near` of a sprite) */
  pixel(p: THREE.Vector3, front = .4): number {
    const c = this.ctx.world.camera, e = c.matrixWorldInverse.elements;
    return Math.max(.1, -(e[2] * p.x + e[6] * p.y + e[10] * p.z + e[14]) - front) * 2 * Math.tan(c.fov * Math.PI / 360) / (retroSize.value as THREE.Vector2).y;
  }
  /** Pictures that get large exist in two sizes. The finer one (`_xl`) is taken when the other would show blocks of two pixels and more from here (see `whole` of a sprite). `h` = height of the small one in texels */
  sharp(kind: string, h: number, p: THREE.Vector3, size: number, tail = ''): string { return kind + (size / h > this.pixel(p) * 1.35 ? '_xl' : '') + tail; }

  /** One picture painted in several sizes: the one that shows one texel per pixel from here. The one that is `shown` keeps its place until another fits clearly better */
  fitting(sizes: readonly Strip[], shown: Strip, p: THREE.Vector3, size: number): Strip {
    const h = size / this.pixel(p); let best = shown, off = Math.abs(Math.log(h / shown.h)) - .05;
    for (let i = 0; i < sizes.length; i++) { const d = Math.abs(Math.log(h / sizes[i].h)); if (d < off) { off = d; best = sizes[i]; } }
    return best;
  }

  /* ------------------------------------------------------------ many small things */
  /** hot specks that draw lines, bounce and step down the ramp */
  sparks(p: THREE.Vector3, axis: THREE.Vector3, n: number, angle: number, speed: number, life: number, ramp: string, size = .022, bounce = .5, grav = 12): void {
    const { r } = this;
    for (let i = 0; i < n; i++) {
      const d = randCone(this.d, axis, angle, r), v = speed * (.35 + .8 * r.f()), q = this.s.spawn('comet', p.x + d.x * .06, p.y + d.y * .06, p.z + d.z * .06, size);
      q.vx = d.x * v; q.vy = d.y * v; q.vz = d.z * v;
      q.line = .042; q.grav = grav; q.bounce = bounce; q.drag = .9; q.life = life * (.4 + .8 * r.f());
      q.ramp = this.R[ramp]; q.gain = 1.5; q.cover = .3; q.whole = 0; q.layer = 4; q.near = .05;
    }
  }
  /** specks of light that rise and sway */
  embers(p: THREE.Vector3, n: number, spread: number, out: number, up: number, life: number, ramp: string, delay = 0, size = .02): void {
    const { r } = this;
    for (let i = 0; i < n; i++) {
      const d = randDir(this.d, r), v = out * (.3 + .9 * r.f());
      const q = this.s.spawn('px', p.x + d.x * spread * r.f(), Math.max(.03, p.y + d.y * spread * r.f()), p.z + d.z * spread * r.f(), size * (r.f() < .25 ? 2 : 1));
      q.vx = d.x * v; q.vy = Math.abs(d.y) * v * .5 + up * (.5 + r.f()); q.vz = d.z * v;
      q.drag = 1.3; q.grav = -.25; q.sway = .05; q.swayHz = .5 + r.f() * .7; q.phase = r.f(); q.life = life * (.4 + .8 * r.f()); q.age = -delay * r.f();
      q.ramp = this.R[ramp]; q.gain = 1.25; q.whole = 0; q.layer = 4;
    }
  }
  /** a star of four needles that winks once */
  glint(x: number, y: number, z: number, size: number, ramp: string): Sprite {
    const q = this.s.spawn(this.sharp('glint', 16, this.f.set(x, y, z), size, '_' + ramp), x, y, z, size);
    q.gain = 1.3; q.near = .3; q.layer = 5;
    return q;
  }
  /** several of them around a point, one after the other */
  glints(p: THREE.Vector3, n: number, spread: number, ramp: string, delay: number, size = .5): void {
    const { r } = this;
    for (let i = 0; i < n; i++) {
      const d = randDir(this.d, r), k = spread * (.4 + .6 * r.f()), q = this.glint(p.x + d.x * k, Math.max(.12, p.y + d.y * spread * r.f()), p.z + d.z * k, size * (.7 + .6 * r.f()), ramp);
      q.age = -delay * r.f(); q.fps = 12 + r.f() * 8; q.vy = .15;
    }
  }
  /** a cloud of dust, or smoke */
  puff(x: number, y: number, z: number, size: number, vx: number, vy: number, vz: number, tone = 1, delay = 0, smoke = false): Sprite {
    const { r } = this, q = this.s.spawn(smoke ? 'smoke' : this.sharp(r.f() < .5 ? 'dust' : 'dust2', 32, this.f.set(x, y, z), size), x, y, z, size);
    q.vx = vx; q.vy = vy; q.vz = vz; q.drag = 2.6;
    q.fps = 9 + r.f() * 4; q.life = q.strip.n / q.fps; q.age = -delay; q.flip = r.f() < .5;
    q.r = q.g = q.b = tone; q.alpha = .9; q.fade = .2; q.soft = .22; q.layer = 0; q.near = .12; q.whole = .5;
    return q;
  }
  /** a ring of dust that runs outwards. `open` = none of it towards the lens: the view on both fighters stays free */
  ring(at: THREE.Vector3, n: number, r0: number, y: number, size: number, speed: number, up: number, tone: number, open = false): void {
    const { r } = this, e = this.ctx.world.camera.matrixWorld.elements;
    for (let i = 0; i < n; i++) {
      const a = (i + r.f() * .7) / n * TAU, c = Math.cos(a), s = Math.sin(a);
      if (!open || c * e[8] + s * e[10] < .45) this.puff(at.x + c * r0, y, at.z + s * r0, size * (.8 + .5 * r.f()), c * speed, up, s * speed, tone, .03 * r.f());
    }
  }
  /** Gold is knocked off the gilded knight: coins that spin, ring on the floor and blink out */
  coins(p: THREE.Vector3, dir: THREE.Vector3, n: number, force = 1): void {
    const { r } = this;
    for (let i = 0; i < n; i++) {
      const d = randCone(this.d, dir, .95, r), v = force * (1.5 + 2.4 * r.f()), q = this.s.spawn('coin', p.x + d.x * .12, p.y + d.y * .12, p.z + d.z * .12, .13);
      q.vx = d.x * v; q.vy = Math.abs(d.y) * v + 1.3 + r.f(); q.vz = d.z * v; q.grav = 9.8; q.bounce = .5; q.flat = this.s.strip.coin_flat;
      q.from = r.f() * 8; q.fps = 11 + 8 * r.f(); q.loop = true; q.life = 1.5 + r.f() * 1.1; q.blink = .32; q.layer = 4; q.near = .05; q.whole = .5;
    }
  }

  /* ------------------------------------------------------------ one large picture */
  /** right where it happens, in front of everything */
  big(kind: string, p: THREE.Vector3, size: number, layer = 5, gain = 1.25, delay = 0): Sprite {
    const q = this.s.spawn(kind, p.x, p.y, p.z, size);
    q.layer = layer; q.gain = gain; q.near = .45; q.age = -delay; q.whole = .5; q.soft = .22;
    return q;
  }
  /** The great pictures of light. Both fighters stay in front of them as figures, so a blow never hides who struck and who was hit */
  private great(kind: string, p: THREE.Vector3, size: number, layer: number, gain: number, fps: number, delay: number): Sprite {
    const q = this.big(kind, p, size, layer, gain, delay);
    q.under = true; q.fps = fps; q.life = q.strip.n / fps; q.whole = .7;
    return q;
  }
  /** a star of needles */
  star(p: THREE.Vector3, size: number, layer: number, gain: number, fps: number, delay = 0, ramp = 'gold'): Sprite { return this.great(this.sharp('nova', 128, p, size, '_' + ramp), p, size, layer, gain, fps, delay); }
  /** a thin ring that runs ahead of it */
  halo(p: THREE.Vector3, size: number, layer: number, gain: number, fps: number, delay = 0, ramp = 'gold'): Sprite { return this.great(this.sharp('halo', 128, p, size, '_' + ramp), p, size, layer, gain, fps, delay); }
  /** a ball of fire */
  blast(p: THREE.Vector3, size: number, layer: number, gain: number, fps: number): Sprite { return this.great(this.sharp('boom', 96, p, size), p, size, layer, gain, fps, 0); }
  /** fire that shoots out of the floor */
  pillar(x: number, z: number, size: number, fps: number, delay = 0): Sprite {
    const p = this.f.set(x, 0, z), q = this.great(this.sharp('pillar', 128, p, size), p, size, 3, 1.2, fps, delay);
    q.ay = 1; q.foot = .5; q.cover = .5; q.near = .1; q.soft = 0;
    return q;
  }
  /** a pool of light in the air, added to the room */
  light(p: THREE.Vector3, size: number, life: number, r: number, g: number, b: number): Sprite {
    const q = this.s.spawn('glow', p.x, p.y, p.z, size);
    q.under = true; q.life = life; q.loop = true; q.cover = 0; q.fade = .9; q.r = r; q.g = g; q.b = b; q.layer = 1; q.near = .3; q.whole = 0;
    return q;
  }
}
