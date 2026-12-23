/** Light and lens: the four effect lights and the rings that bend the picture. One conductor for both looks. */
import * as THREE from 'three/webgpu';
import { glow, ripples, vfxLights } from '../../render/api';
import type { Ctx } from './ctx';
import type { Rig } from './rig';
import { hyp, Pulse, smooth } from './util';

interface Ring { p: THREE.Vector3; age: number; life: number; speed: number; r0: number; k: number }

export class Stage {
  private flash = new Pulse(); /** what goes on burning on the floor after a blow of the mace */ private coals = new Pulse(); private magic = new Pulse(); private rings: Ring[] = Array.from({ length: 4 }, () => ({ p: new THREE.Vector3(), age: 9, life: .001, speed: 1, r0: 0, k: 0 })); private next = 0; private v = new THREE.Vector3();
  /** steady light of circlets and potion, set every frame by whoever needs it */ glow = 0; readonly glowPos = new THREE.Vector3(); private glowV = 0; private glowAt = new THREE.Vector3();
  constructor(private ctx: Ctx, private rig: Rig) { vfxLights.sword.color.setRGB(.42, .72, 1); vfxLights.mace.color.setRGB(1, .6, .17); vfxLights.magic.color.setRGB(1, .58, .20); vfxLights.sword.distance = 5; vfxLights.mace.distance = 9; vfxLights.flash.distance = 15; vfxLights.magic.distance = 8;
    ctx.on('boss:impact', e => this.slam(e.point, e.power));
  }
  /** a flash of light at p. cd = candela at the start, a wall torch has 40 */
  bang(p: THREE.Vector3, cd: number, halfLife: number, r = 1, g = .7, b = .3, lift = .5) { const L = vfxLights.flash; if (cd < this.flash.v * .6) return; L.position.set(p.x, p.y + lift, p.z); L.color.setRGB(r, g, b); this.flash.v = 0; this.flash.hit(cd, halfLife); }
  /** The mace meets the floor. A blink of light that throws everything around it out of the dark, then the fire in the cracks lights both fighters from below until it is burnt down.
   *  Right beside the knight it stands higher and is weaker: an arm's length behind his cape it would burn the cloth to one flat orange */
  private slam(p: THREE.Vector3, power: number) { const c = this.rig.chest, near = 1 - smooth(1.2, 3, hyp(p.x - c.x, p.z - c.z)); this.bang(p, (90 + 90 * power) * (1 - .5 * near), .035 + .02 * power, 1, .56, .19, 1.5 + 1.4 * near); this.coals.hit((16 + 16 * power) * (1 - .4 * near), .16 + .10 * power); }
  /** bends the picture along a ring that runs outwards. strength .02 = strong, speed in screen heights per second at 4 m */
  ripple(p: THREE.Vector3, strength: number, speed: number, life: number, r0 = .02) { const o = this.rings[this.next]; this.next = (this.next + 1) % 4; o.p.copy(p); o.age = 0; o.life = life; o.speed = speed; o.r0 = r0; o.k = strength; }
  /** real = seconds on the wall clock: a flash goes on fading while a hit-stop holds the fight */
  update(dt: number, real: number, sword: number, mace: number) {
    const L = vfxLights, { rig, ctx } = this; if (rig.ready) { L.sword.position.copy(rig.sword.mid); L.mace.position.copy(rig.mace.seg.tip); if (L.mace.position.y < .5) L.mace.position.y = .5; } L.sword.intensity = sword; L.mace.intensity = mace; L.flash.intensity = this.flash.update(real) + (ctx.coals = this.coals.update(dt));
    glow.red.value = Math.min(1, rig.gaze() * 1.4); glow.gold.value = .05 + .95 * Math.min(1, rig.awake.v * 1.2); glow.blue.value = rig.breath.v; // eyes, runes and embers in the metal go out with whoever they belong to
    // the magic light glides to a new owner instead of jumping
    const want = this.glow; if (want > 0) { if (this.glowV < .5) this.glowAt.copy(this.glowPos); else this.glowAt.lerp(this.glowPos, 1 - Math.exp(-dt * 25)); } this.glowV += (want - this.glowV) * (1 - Math.exp(-dt * (want > this.glowV ? 16 : 7))); L.magic.position.copy(this.glowAt); L.magic.intensity = this.glowV + this.magic.update(dt); this.glow = 0;
    const cam = ctx.world.camera; for (let i = 0; i < 4; i++) { const o = this.rings[i], out = ripples.value[i]; if (o.age >= o.life) { out.w = 0; continue; } o.age += dt; const t = o.age / o.life, q = this.v.copy(o.p).applyMatrix4(cam.matrixWorldInverse), z = -q.z; if (z < .3 || t >= 1) { out.w = 0; continue; } q.applyMatrix4(cam.projectionMatrix); out.set(q.x * .5 + .5, .5 - q.y * .5, (o.r0 + o.speed * o.life * (1 - Math.pow(1 - t, 2.2)) * .5) * 4 / Math.max(z, 1.2), o.k * (1 - t) * (1 - t) * Math.min(1, 5 / z)); }
  }
  clear() { this.flash.v = this.coals.v = this.magic.v = 0; this.glowV = 0; for (const o of this.rings) o.age = 9; }
}
