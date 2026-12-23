/** Clip events as the rules see them, and what a clip really does in space (measured from the animation itself at load). */
import * as THREE from 'three/webgpu';
import type { ClipEvent, ClipEventName, ClipMeta, Frame, ICharacter, Segment } from '../core/types';
import { saturate } from '../core/math';

/** steps add up to 1.6999 where the clip says 1.7: what belongs to this picture must not come with the next one */
const EPS = 1e-4;

/**
 * Runs along a clip on game time and hands out its events, in order, exactly once.
 * It advances by the same dt as the animator, so rules and picture cannot drift apart, and it works for overlays too.
 *
 * Clips may only be started before `advance` or after `character.update` of a step, never from an event handler,
 * otherwise the animator would be one step ahead.
 */
export class ClipClock {
  clip: string | null = null; meta: ClipMeta | null = null; t = 0; speed = 1;
  private i = 0;

  start(clip: string, meta: ClipMeta, speed = 1, startAt = 0) {
    this.clip = clip; this.meta = meta; this.speed = speed; this.t = startAt; this.i = 0;
    while (this.i < meta.events.length && meta.events[this.i].t < startAt) this.i++;
  }
  stop() { this.clip = null; this.meta = null; this.t = 0; this.i = 0; }

  /** frac = where inside this step (0..1) the event happened */
  advance(dt: number, fire: (e: ClipEvent, frac: number) => void) {
    const m = this.meta; if (!m) return;
    const t0 = this.t, t1 = t0 + dt * this.speed; this.t = t1;
    while (this.i < m.events.length && m.events[this.i].t <= t1 + EPS) { const e = m.events[this.i++]; fire(e, t1 > t0 ? saturate((e.t - t0) / (t1 - t0)) : 0); }
  }
  get running() { return this.meta !== null; }
  get done() { return this.meta !== null && this.t >= this.meta.duration - 1e-3; }
}

/** time of the n-th event of that name, or `fallback` as a fraction of the duration */
export function eventTime(m: ClipMeta, name: ClipEventName, fallback: number, nth = 0): number {
  for (const e of m.events) if (e.n === name && nth-- === 0) return e.t;
  return m.duration * fallback;
}

/** The window hit_on..hit_off of a swing. `serial` changes with every swing, `hit` stops a second hit of the same one. */
export class Strike<K extends string = string> {
  open = false; closing = false; hit = false; serial = 0; kind = '' as K;
  /** part of the current step in which the weapon was sharp */
  from = 0; to = 1;
  begin(kind: K, frac: number) { this.open = true; this.closing = false; this.hit = false; this.serial++; this.kind = kind; this.from = frac; this.to = 1; }
  end(frac: number) { if (this.open) { this.closing = true; this.to = frac; } }
  /** after hit detection has used the step */
  flush() { this.from = 0; if (this.closing) { this.open = this.closing = false; } }
  cancel() { this.open = this.closing = false; }
}

/* --------------------------------------------------------------- measuring */

/** numbers per picture in StrikeShape.cut: clip time, grip x y z, tip x y z */
export const CUT = 7;

export interface StrikeShape {
  kind: string; on: number; off: number;
  /** how far from the root the weapon still meets a standing man in front of him (m, axis of the weapon) */
  reach: number;
  /** the same for the worst direction all around, 0 if a direction is not covered at all */
  around: number;
  /** clip time when the weapon has come down to a man at two thirds of the reach */
  contact: number;
  /** the weapon in every picture of the strike as seen from the root, CUT numbers each */
  cut: Float32Array;
  /** how far from the root its tip is when the strike is over (m) */
  land: number;
  /** the direction in which the head meets him at `contact`, seen from the root (rad, positive to the left): a stroke that goes across is low, at the height of a man, only there */
  bearing: number;
  /** the angle the tip goes round him, rad, positive the way his yaw grows */
  round: number;
}
export interface ClipShape {
  duration: number;
  strikes: StrikeShape[];
  /** metres the root has moved forward since the start of the clip, one value per 1/60 s */
  path: Float32Array;
  /** how far in front of the root his head is in the last picture */
  head: number;
}

/** forward travel of the root between two clip times */
export function travel(s: ClipShape, t0: number, t1: number): number { return along(s.path, t1) - along(s.path, t0); }
function along(path: Float32Array, t: number): number { const x = Math.min(Math.max(t * 60, 0), path.length - 1), i = Math.floor(x); return path[i] + (path[Math.min(i + 1, path.length - 1)] - path[i]) * (x - i); }

interface Open { kind: string; on: number; off: number; reach: number; bins: Float32Array; hits: { t: number; r: number }[]; cut: number[]; round: number; last: number }

/**
 * Plays the clips once with nobody watching and writes down reach and lunge, so the rules know the final animations without hard-coded numbers.
 * @param tall height of the victim: whatever stays above goes over his head
 */
export function measureClips(ch: ICharacter, clips: string[], tall: number, fallbackKind: (clip: string) => string): Record<string, ClipShape> {
  const out: Record<string, ClipShape> = {}, f: Frame = { dt: 1 / 60, realDt: 1 / 60, time: 0, frame: 0, probe: true };
  const home = ch.root.position.clone(), yaw = ch.root.rotation.y, seg: Segment = { base: new THREE.Vector3(), tip: new THREE.Vector3() }, scale = ch.rootMotionScale, head = new THREE.Vector3();
  ch.root.position.set(0, 0, 0); ch.root.rotation.y = 0; ch.rootMotionScale = 1;
  for (const clip of clips) {
    if (!ch.animator.has(clip)) continue;
    const m = ch.animator.meta(clip), n = Math.ceil(m.duration * 60), path = new Float32Array(n + 1), strikes: StrikeShape[] = [];
    let open: Open | null = null, ev = 0, z = 0;
    const close = () => {
      if (!open) return; const o = open, c = o.cut, l = c.length; open = null;
      const contact = (o.hits.find(h => h.r > o.reach * .66) ?? { t: (o.on + o.off) / 2 }).t; let at = 0; while (at + CUT < l && c[at] < contact - EPS) at += CUT;
      strikes.push({
        kind: o.kind, on: o.on, off: o.off, reach: o.reach, around: Math.min(...o.bins), contact,
        cut: new Float32Array(c), land: l ? Math.hypot(c[l - 3], c[l - 1]) : 0, bearing: l ? Math.atan2(c[at + 4], c[at + 6]) : 0, round: o.round,
      });
    };
    ch.animator.play(clip, { fade: 0, restart: true, speed: 1 });
    for (let i = 1; i <= n; i++) {
      ch.update(f); z += ch.rootMotion.z; path[i] = z;
      const t = i / 60; let over = false;
      while (ev < m.events.length && m.events[ev].t <= t + EPS) {
        const e = m.events[ev++];
        if (e.n === 'hit_on') { close(); open = { kind: String(e.data?.k ?? fallbackKind(clip)), on: e.t, off: m.duration, reach: 0, bins: new Float32Array(16), hits: [], cut: [], round: 0, last: NaN }; }
        else if (e.n === 'hit_off' && open) { (open as Open).off = e.t; over = true; }   // the last picture still counts: a slam often reaches a man only there
      }
      if (!open) continue;
      ch.weapon(seg); const o = open as Open, a = Math.atan2(seg.tip.x, seg.tip.z);
      o.cut.push(t, seg.base.x, seg.base.y, seg.base.z, seg.tip.x, seg.tip.y, seg.tip.z);
      if (o.last === o.last) o.round += Math.atan2(Math.sin(a - o.last), Math.cos(a - o.last)); o.last = a;
      for (let k = 0; k <= 12; k++) {
        const q = k / 12, x = seg.base.x + (seg.tip.x - seg.base.x) * q, y = seg.base.y + (seg.tip.y - seg.base.y) * q, zz = seg.base.z + (seg.tip.z - seg.base.z) * q;
        if (y > tall) continue;
        const r = Math.hypot(x, zz), az = Math.atan2(x, zz), b = Math.floor((az / Math.PI * .5 + .5) * 16) & 15;
        if (r > o.bins[b]) o.bins[b] = r;
        if (Math.abs(az) < .6) { if (r > o.reach) o.reach = r; o.hits.push({ t, r }); }
      }
      if (over) close();
    }
    close(); ch.worldPos('head', head);
    out[clip] = { duration: m.duration, strikes, path, head: head.z };
  }
  ch.root.position.copy(home); ch.root.rotation.y = yaw; ch.rootMotionScale = scale;
  ch.reset?.(); ch.animator.toLocomotion(0);
  return out;
}
