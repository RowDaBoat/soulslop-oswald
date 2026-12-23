/**
 * Keeps the game fluid: when frames come late because of the GPU the scene is drawn smaller, when there is room again it grows back. The temporal filter always
 * rebuilds the full picture, so a step is hard to see.
 * Two witnesses are needed to shrink, the clock between frames and the GPU's own timer. Either one alone lies: a busy processor also delays frames, and a GPU
 * with little to do lowers its clock until the same work fills the time (measured here: 11 ms at full size and 11 ms at half size). So nothing can be
 * computed in advance: growing is an experiment, and a failed one makes the next wait longer. Browsers without timestamp queries only have the first witness.
 * The clock counts the late frames. An average would hide them: with every fourth frame late the game stutters, and the middle one is still on time.
 */
import type { Profiler } from './gpu';

const STEPS = [1, .85, .75, .67, .6, .5];
/** compared with the time a frame has: GPU work that is too much, and a gap that means "missed the screen" */
const SLOW = .85, LATE = 1.1;
/** share of late frames that is too much, and the one below which it dares to grow */
const MANY = .07, FEW = .02;
/** seconds between two decisions, and what they need at least: frames, and timed frames */
const EVERY = .7, FRAMES = 8, SAMPLES = 4;

export class AutoScale {
  private step = 0; private largest = 1;
  private clock = 0; private last = 0; private lastRise = -1e9; private quiet = 0;
  private n = 0; private late = 0; private sum = 0;
  /** seconds without trouble before it dares to grow */
  private patience = 6;
  /** GPU milliseconds per frame, median of the last measurements, 0 until known */
  ms = 0;

  constructor(private readonly prof: Profiler, private readonly timed: boolean, largest: number) { this.setLargest(largest); }

  setLargest(largest: number): void {
    this.largest = largest;
    this.patience = 6;
    this.jump(Math.max(0, STEPS.findIndex(s => s <= largest + 1e-3)));
  }
  /** Size to draw at from now on. `dt` = real time since the last frame, `frame` = milliseconds a frame should take */
  update(dt: number, frame: number): number {
    if (dt > .25) return this.value; // the tab was hidden or something loaded
    this.clock += dt;
    this.n++;
    this.sum += dt * 1000;
    if (dt * 1000 > frame * LATE) this.late++;
    if (this.clock - this.last < EVERY || this.n < FRAMES || this.timed && this.prof.count('frame') < SAMPLES) return this.value;

    const late = this.late / this.n, mean = this.sum / this.n;
    this.last = this.clock;
    this.n = this.late = this.sum = 0;
    if (this.timed) this.ms = this.prof.quantile('frame', .5, 12);
    const ms = this.timed ? this.ms : mean * .8, now = STEPS[this.step], up = this.step ? STEPS[this.step - 1] : 9;
    if (late > MANY && ms > SLOW * frame) {
      this.quiet = this.clock;
      if (this.step === STEPS.length - 1) return this.value;
      if (this.clock - this.lastRise < 5) this.patience = Math.min(120, this.patience * 2); // growing was a mistake
      this.jump(Math.min(STEPS.length - 1, this.step + (ms > SLOW * frame * 1.8 ? 2 : 1)));
    } else if (up <= this.largest + 1e-3 && late < FEW && this.clock - this.quiet > this.patience && ms * (up / now) ** 2 * .7 < SLOW * frame) {
      this.lastRise = this.quiet = this.clock;
      this.jump(this.step - 1);
    }
    return this.value;
  }
  private get value(): number { return Math.min(this.largest, STEPS[this.step]); }
  private jump(step: number): void {
    this.step = step;
    this.n = this.late = this.sum = 0;
    this.last = this.clock;
    this.prof.reset();
  }
}
