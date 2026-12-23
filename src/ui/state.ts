/** What the hud knows. Read from the world once per frame, never written back. All clocks are real seconds. */
import { ENDING } from '../core/config.ending';
import type { FlowState, StyleName, World } from '../core/types';
import { LESSONS, TEXT, type Lesson } from './controls';
import { seg, smooth } from './anim';
import { Menu } from './menu';

/** A bar value with a delayed ghost: the value drops at once, the ghost waits, then falls after it. */
export class Lag {
  value = 1; ghost = 1; private hold = 0;
  /** delay before the ghost falls, its speed, and how fast the value climbs back (all in bar lengths per second) */
  constructor(private readonly delay: number, private readonly fall: number, private readonly rise: number, private readonly jump = 0.004) {}
  snap(v: number): void { this.value = this.ghost = v; this.hold = 0; }
  step(target: number, dt: number): void {
    if (target < this.value) {
      // a steady drain (shield up) is no blow: the ghost only waits for real jumps
      if (this.value - target > this.jump) this.hold = this.delay;
      this.value = target;
    } else if (target > this.value) this.value = Math.min(target, this.value + this.rise * dt);
    if (this.ghost <= this.value) this.ghost = this.value;
    else if (this.hold > 0) this.hold -= dt;
    else this.ghost = Math.max(this.value, this.ghost - (this.fall + (this.ghost - this.value) * 1.6) * dt);
  }
  get trailing(): boolean { return this.ghost > this.value + 1e-4; }
}

const NEVER = 1e9;
/** Hints of the fight: the first comes so many seconds after the player has control, stays so long at most, the next one follows after a breath. Nobody hears one in more than three battles */
const TEACH = { from: 0.6, stay: 11, breath: 1.8, battles: 3 };

export class HudState {
  flow: FlowState = 'loading'; prev: FlowState = 'loading';
  /** seconds in this flow state, and since the fight last began or ended */
  flowT = 0; fightT = NEVER; endT = NEVER;
  /** the last battle was won. Valid from victory or defeat on */
  won = false;

  hp = new Lag(0.75, 0.22, 0.62); stamina = new Lag(0.35, 0.55, 6, 0.03); boss = new Lag(0.95, 0.16, 0.8);
  potions = 5; maxPotions = 5;
  /** seconds since these last happened */
  hurtT = NEVER; exhaustedT = NEVER; drinkT = NEVER; healT = NEVER; emptyT = NEVER; brokenT = NEVER; parryT = NEVER; bossHitT = NEVER; lockT = NEVER;
  /** size of the last blow the player took, 0..1 */
  hurt = 0;
  /** damage dealt to the boss in the running exchange */
  dealt = 0;
  locked = false;
  /** Oswald is in his second phase, and since when */
  rage = false; rageT = NEVER;

  paused = false; pausedT = NEVER; readonly menu = new Menu();
  /** one line about the chosen entry of the pause panel */
  get note(): string {
    const i = this.menu.item, f = this.flow; return i !== 'resume' ? TEXT.menu[i].note : f !== 'victory' && f !== 'defeat' && f !== 'retry_prompt' ? TEXT.rest.fight : this.won ? TEXT.rest.victory : TEXT.rest.defeat;
  }
  /** 0..1: the words of the victory have been read, now they and the dusk give way, so that he can walk about */
  get calm(): number { return this.won && this.flow === 'retry_prompt' ? smooth(seg(this.flowT, 2, 4.5)) : 0; }
  device: 'mouse' | 'gamepad' = 'mouse';
  /** clock of the whole hud, for idle motion */
  time = 0;
  /** seconds since the look changed, and the one that was asked for but is still being prepared */
  swapT = NEVER; wish: StyleName | null = null; wishT = NEVER;
  /** the entrance was asked to end: since when, and for how long a second press counts */
  askT = NEVER; askFor = 0;
  /** hint of the fight: number in LESSONS (or none), how long it has been there, and how long ago it was followed or given up */
  lesson = -1; lessonT = 0; lessonOut = NEVER;
  /** the screen starts black and opens (battle restart) */
  openT = NEVER;

  private bossHp = -1; private playerHp = -1; private readonly learned = LESSONS.map(() => false); private readonly told = LESSONS.map(() => 0);

  /** one hud frame. Everything of w may still be missing while the game loads */
  read(w: World | null, dt: number): void {
    const p = w?.player, b = w?.boss, paused = !!w?.paused;
    // the interface goes on in a pause, everything that belongs to the shot or to the fight rests with it
    const k = paused ? 0 : dt;
    this.time += dt; this.swapT += dt; this.wishT += dt; this.pausedT += dt; this.flowT += k; this.openT += k; this.lockT += k; this.rageT += k;
    if (w) this.enter(w.flow);
    if (paused !== this.paused) { this.paused = paused; this.pausedT = 0; if (paused) this.menu.open(this.flow !== 'intro'); }
    if (w?.device) this.device = w.device;
    this.fightT += k; this.endT += k; this.hurtT += k; this.exhaustedT += k; this.drinkT += k; this.healT += k; this.emptyT += k; this.brokenT += k;
    this.parryT += k; this.bossHitT += k; this.askT += k;
    if (p) {
      if (this.playerHp >= 0 && p.hp < this.playerHp - 0.5) { this.hurt = (this.playerHp - p.hp) / p.maxHp; this.hurtT = 0; }
      this.playerHp = p.hp;
      this.hp.step(p.hp / p.maxHp, k); this.stamina.step(Math.max(0, p.stamina) / p.maxStamina, k);
      this.potions = p.potions; this.maxPotions = p.maxPotions;
    }
    if (b) {
      if (this.bossHp >= 0 && b.hp < this.bossHp - 0.5) {
        if (this.bossHitT > 2.6) this.dealt = 0;
        this.dealt += this.bossHp - Math.max(0, b.hp); this.bossHitT = 0;
      }
      this.bossHp = b.hp; this.boss.step(b.hp / b.maxHp, k);
      const rage = b.phase === 2; if (rage !== this.rage) { this.rage = rage; this.rageT = rage ? 0 : NEVER; }
    }
    const c = w?.camRig; if (c) { const on = c.mode === 'target' && !!c.target; if (on !== this.locked) { this.locked = on; this.lockT = 0; if (on) this.learn('lock'); } }
    this.teach(k);
  }

  /** he has done it once, nobody needs to tell him any more */
  learn(id: Lesson): void { this.learned[LESSONS.findIndex(l => l.id === id)] = true; }

  private teach(dt: number): void {
    if (this.flow !== 'fight') { this.lesson = -1; return; }
    const on = this.lesson >= 0 && this.lesson < LESSONS.length; this.lessonT += dt; this.lessonOut += dt;
    if (on && this.lessonOut >= NEVER && (this.learned[this.lesson] || this.lessonT > TEACH.stay)) this.lessonOut = 0;
    if (on ? this.lessonOut < TEACH.breath || this.lessonOut >= NEVER : this.lesson >= 0 || this.fightT < TEACH.from) return;
    do this.lesson++; while (this.lesson < LESSONS.length && (this.learned[this.lesson] || this.told[this.lesson] >= TEACH.battles));
    if (this.lesson < LESSONS.length) this.told[this.lesson]++; this.lessonT = 0; this.lessonOut = NEVER;
  }

  /** The flow has changed. The hud calls it from the event, so that no state is missed when the game makes many steps between two frames */
  enter(f: FlowState): void {
    if (f === this.flow) return; this.prev = this.flow; this.flow = f; this.flowT = 0;
    if (f === 'fight') this.fightT = 0; this.askT = NEVER;
    if (f === 'victory' || f === 'defeat') { this.endT = 0; this.won = f === 'victory'; }
    // the words wait until the fallen lies, but the prompt never stands without them
    if (f === 'retry_prompt') this.endT = Math.max(this.endT, ENDING[this.won ? 'victory' : 'defeat'].prompt);
    if (f === 'intro' || (f === 'fight' && this.prev !== 'intro')) {
      this.hp.snap(1); this.stamina.snap(1); this.boss.snap(1); this.playerHp = this.bossHp = -1; this.dealt = 0;
      this.hurtT = this.exhaustedT = this.drinkT = this.healT = this.emptyT = this.brokenT = this.bossHitT = this.parryT = NEVER; this.endT = NEVER;
      if (this.prev !== 'title' && this.prev !== 'loading') this.openT = 0;
    }
  }
}
