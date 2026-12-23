/** Where the two fighters may stand in relation to each other. */
import * as THREE from 'three/webgpu';
import { CFG } from '../core/config';
import { saturate } from '../core/math';
import type { Game } from './context';

const KNIGHT = CFG.player.radius, OSWALD = CFG.boss.radius, FALL = CFG.boss.fall;
const a = new THREE.Vector3(), b = new THREE.Vector3();

/**
 * The two bodies cannot stand in each other. Alive the knight gives way, unless a wall is behind him. A dead knight stays where he fell, then it is Oswald who stops.
 * Oswald on the ground is long: trunk and legs count one by one, until he has burnt away.
 */
export function keepApart(g: Game) {
  const p = g.player, o = g.boss; if (!o.solid || p.state === 'enter') return;
  if (!o.alive) {
    if (!p.alive) return; const ch = o.character;
    outOf(g, ch.worldPos('pelvis', a), ch.worldPos('head', b), FALL.body); outOf(g, a, ch.worldPos('foot_l', b), FALL.legs); outOf(g, a, ch.worldPos('foot_r', b), FALL.legs);
    return;
  }
  const min = KNIGHT + OSWALD; let dx = p.pos.x - o.pos.x, dz = p.pos.z - o.pos.z, d = Math.hypot(dx, dz); if (d >= min) return;
  if (d < 1e-4) { dx = Math.sin(o.yaw); dz = Math.cos(o.yaw); d = 1; }
  dx /= d; dz /= d;
  if (p.alive) {
    p.pos.x = o.pos.x + dx * min; p.pos.z = o.pos.z + dz * min; against(p.vel, dx, dz);
    if (!g.w.arena.collide(p.pos, KNIGHT)) return;
    dx = p.pos.x - o.pos.x; dz = p.pos.z - o.pos.z; d = Math.hypot(dx, dz) || 1; if (d >= min) return; dx /= d; dz /= d;
  }
  o.pos.x = p.pos.x - dx * min; o.pos.z = p.pos.z - dz * min; against(o.vel, -dx, -dz); g.w.arena.collide(o.pos, OSWALD);
}

/** The knight stands beside this part of the fallen giant, not in it. From what comes down on him he steps back on his own feet, what lies still stops him */
function outOf(g: Game, from: THREE.Vector3, to: THREE.Vector3, thick: number) {
  const p = g.player, ex = to.x - from.x, ez = to.z - from.z, l = ex * ex + ez * ez, u = l > 1e-6 ? saturate(((p.pos.x - from.x) * ex + (p.pos.z - from.z) * ez) / l) : 0;
  let dx = p.pos.x - from.x - ex * u, dz = p.pos.z - from.z - ez * u; const d = Math.hypot(dx, dz), deep = thick + KNIGHT - d; if (deep <= 0 || d < 1e-4) return;
  dx /= d; dz /= d; const push = Math.min(deep * 60, CFG.player.stepBack);
  p.pos.x += dx * deep; p.pos.z += dz * deep; p.vel.x += dx * push; p.vel.z += dz * push; g.w.arena.collide(p.pos, KNIGHT);
}

/** whoever runs against a body is not running any more: takes out of a velocity what goes against the direction x z */
function against(v: THREE.Vector3, x: number, z: number) { const into = v.x * x + v.z * z; if (into < 0) { v.x -= into * x; v.z -= into * z; } }
