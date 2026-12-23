/**
 * Time. One displayed frame is cut into simulation steps of at most 1/50 s, so that fast weapons are sampled finely enough and a slow
 * machine plays the same rules as a fast one. On a 60, 90 or 120 Hz screen that is exactly one step per picture: what you see is what was
 * simulated and nothing has to be interpolated.
 *
 * Hit-stop and slow motion bend game time (Frame.dt), wall time (Frame.realDt) runs on for the camera, the hud and the shake.
 */
import type { Frame } from './types';
import { ramp } from './math';

const MAX_STEP = 1 / 50, MAX_FRAME = 0.1;

export class GameLoop {
  /** accumulated game time */
  time = 0; frame = 0; paused = false;
  private stop = 0;
  private slow = 1; private slowLeft = 0; private slowEase = 0;
  private readonly simFrame: Frame = { dt: 0, realDt: 0, time: 0, frame: 0 };
  private readonly viewFrame: Frame = { dt: 0, realDt: 0, time: 0, frame: 0 };

  /** @param sim one rules step. @param view once per displayed frame, dt = game time that passed since the last picture */
  constructor(private sim: (f: Frame, first: boolean) => void, private view: (f: Frame) => void) {}

  /** freeze the picture for a moment to give a blow its weight */
  hitStop(seconds: number) { if (seconds > this.stop) this.stop = seconds; }
  /** slow motion for `seconds` of wall time, easing back to normal speed in the last `ease` seconds */
  slowMotion(scale: number, seconds: number, ease = seconds * .5) { this.slow = scale; this.slowLeft = seconds; this.slowEase = ease; }
  /** battle restart */
  reset() { this.stop = 0; this.slowLeft = 0; this.slow = 1; }
  get frozen() { return this.stop > 0; }

  advance(realDt: number, present = true) {
    realDt = Math.min(Math.max(realDt, 0), MAX_FRAME);
    const v = this.viewFrame; let total = 0;
    this.frame++;
    if (!this.paused && realDt > 0) {
      const n = Math.max(1, Math.ceil(realDt / MAX_STEP - 1e-6)), h = realDt / n, f = this.simFrame;
      for (let i = 0; i < n; i++) {
        let dt = h;
        if (this.stop > 0) { const s = Math.min(this.stop, dt); this.stop -= s; dt -= s; if (this.stop < 1e-6) this.stop = 0; }
        if (this.slowLeft > 0) {
          const k = this.slowLeft < this.slowEase ? this.slow + (1 - this.slow) * (1 - ramp(this.slowLeft, 0, this.slowEase)) : this.slow;
          this.slowLeft -= h; dt *= k;
        }
        this.time += dt; total += dt;
        f.dt = dt; f.realDt = h; f.time = this.time; f.frame = this.frame;
        this.sim(f, i === 0);
      }
    }
    v.dt = total; v.realDt = realDt; v.time = this.time; v.frame = this.frame;
    if (present) this.view(v);
  }
}
