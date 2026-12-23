/**
 * Even steps. A screen with 120 pictures a second can show one of ours for 8 ms or for 16, but never now this and now that: a calm 60 looks better than a restless 90. So on a fast screen
 * the game first tries to deliver every picture, and as soon as too many come late it takes every second one, for good. On a screen with 60 there is nothing to choose, AutoScale helps there.
 */
import * as THREE from 'three/webgpu';
import type { StyleName } from '../core/types';

/** milliseconds a picture may stay at most, a little more than at 60 per second */
const SLOWEST = 17.2;
/** share of late pictures that is felt, share of the time that the graphics card may work, and seconds over which both are looked at */
const MANY = .07, BUSY = .9, WINDOW = 1.2;

class Pace {
  /** milliseconds from one picture of the screen to the next: the shortest that was seen, a loaded machine only makes it look longer */
  private interval = 1000 / 60;
  /** how many of them one of ours stays. The retro look is light and may be fast where the other one is not */
  private hold: Record<StyleName, number> = { souls: 1, retro: 1 };
  look: StyleName = 'souls';
  /** milliseconds the graphics card needs for one of ours, 0 = not known. Work that just fits is late now and then without anybody telling us */
  work: () => number = () => 0;
  private readonly gaps = new Float32Array(48); private readonly sorted = new Float32Array(48);
  private n = 0; private last = 0; private since = 0; private drawn = 0; private late = 0; private time = 0;

  /** milliseconds one of our pictures should stay */
  get frame(): number { return this.hold[this.look] * this.interval; }
  /** it cannot get any calmer: only less work helps now */
  get calmest(): boolean { return this.frame + this.interval > SLOWEST; }

  /** call for every picture of the screen, true = draw one of ours. `now` = the time that requestAnimationFrame gives */
  due(now: number): boolean {
    const gap = now - this.last;
    this.last = now;
    if (gap <= 0) return false;
    if (gap > 250) { this.forget(); return true; } // the tab was hidden or something loaded
    this.gaps[this.n++ % this.gaps.length] = gap;
    if (this.n % this.gaps.length === 0) {
      this.sorted.set(this.gaps);
      this.sorted.sort();
      this.interval = Math.min(this.interval, this.sorted[3]);
    }
    this.since += Math.max(1, Math.round(gap / this.interval));
    if (this.since < this.hold[this.look]) return false;
    if (this.since > this.hold[this.look]) this.late++;
    this.drawn++;
    this.time += this.since * this.interval / 1000;
    this.since = 0;
    if (this.time > WINDOW) {
      if (!this.calmest && (this.late > this.drawn * MANY || this.work() > this.frame * BUSY)) this.hold[this.look]++;
      this.forget();
    }
    return true;
  }
  private forget(): void { this.since = this.drawn = this.late = this.time = 0; }
  /** the window, the screen or the quality is another one: everything has to be found out again */
  restart(): void {
    this.interval = 1000 / 60;
    this.hold = { souls: 1, retro: 1 };
    this.n = 0;
    this.forget();
  }
}
export const pace = new Pace();

/** three's renderer, but its loop runs at our pace */
export class PacedRenderer extends THREE.WebGPURenderer {
  override async setAnimationLoop(f: ((time: number, frame?: XRFrame) => void) | null): Promise<void> {
    return super.setAnimationLoop(f && ((time, frame) => { if (pace.due(time)) f(time, frame); }));
  }
}
