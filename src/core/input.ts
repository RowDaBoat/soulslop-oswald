/**
 * Keyboard, mouse and gamepad, translated into what the player wants. Gameplay never sees a key.
 *
 *                    mouse and keyboard            gamepad (standard mapping)
 *  move              WASD                          left stick
 *  look              mouse                         right stick
 *  light attack      right button                  R1
 *  heavy attack      Shift + right button          R2
 *  raise the shield  hold left button              hold L1
 *  parry             Shift + left button           L2
 *  lock on / off     tap Shift                     R3
 *  switch target     middle button                 flick the right stick (while locked on)
 *  potion            1                             D-pad up
 *  change style      F1 or T                       Start
 *  pause             Esc                           Select / View
 *
 * Shift has two jobs. It is a tap (lock on) only if it is let go quickly and no button was clicked in between, otherwise it was a modifier.
 * Two fingers never land together: Shift may also follow the button within a tenth of a second. The light attack does not wait for that, the heavy one takes its place.
 */
import { clamp } from './math';
import { CFG } from './config';
import { settings } from './settings';

/** 'any' = every new press of something that is meant for the game, except the style swap. 'confirm' = a click, Enter or Space: ends a pause. A pad never sends it, there the menu of the hud says what A does.
 *  'retry' = Space, or the cross of a PlayStation pad (the button at the bottom, on an Xbox pad also the one that is called X) */
export type Command = 'light' | 'heavy' | 'parry' | 'potion' | 'lock' | 'switch' | 'style' | 'pause' | 'any' | 'confirm' | 'retry';
export type Device = 'mouse' | 'gamepad';
/** x (right) and y (up) give the direction of a 'switch' made with the stick, 0/0 means "the next one" */
export interface CommandEvent { c: Command; x: number; y: number }

/** longer than this and Shift was held down on purpose: letting go does not touch the lock */
const TAP = 0.25;
/** so many milliseconds after the button Shift still belongs to it */
const CHORD = 100;
/** Volume, brightness, screenshots, modifiers: nobody means them as "press any button", and the browser or the system keeps what it does with them */
const NOT_ANY = /^(F\d+|Fn|FnLock|Shift.*|Control.*|Alt.*|Meta.*|OS.*|CapsLock|NumLock|ScrollLock|PrintScreen|Pause|ContextMenu|Audio.*|Media.*|Browser.*|Launch.*|Brightness.*|Power|Sleep|WakeUp|Eject|Unidentified|)$/;
const PAD = { A: 0, B: 1, X: 2, Y: 3, L1: 4, R1: 5, L2: 6, R2: 7, SELECT: 8, START: 9, L3: 10, R3: 11, UP: 12, DOWN: 13, LEFT: 14, RIGHT: 15 } as const;
/** pads on which the letter X stands on another button than the cross */
const XBOX = /xbox|xinput|045e/i;
const MOVE_KEYS: Record<string, [number, number]> = { KeyW: [0, 1], KeyS: [0, -1], KeyA: [-1, 0], KeyD: [1, 0] };

/** the browser's own function. A test may put another one in its place, see Input.realPads */
const NATIVE_PADS = typeof navigator !== 'undefined' && /\[native code\]/.test(String(navigator.getGamepads)) ? navigator.getGamepads : null;

/** Never throws: a page policy may forbid gamepads, then the browser's function fails instead of answering "none". */
export function gamepads(): (Gamepad | null)[] { try { return navigator.getGamepads?.() ?? []; } catch { return []; } }

const inHud = (t: EventTarget | null) => t instanceof Element && !!t.closest('[data-ui]');

export class Input {
  /** x right, y forward, length 0..1 */
  readonly move = { x: 0, y: 0 };
  /** camera turn wanted in this frame in radians: x to the right, y downwards */
  readonly look = { x: 0, y: 0 };
  /** the shield button is held */
  block = false;
  device: Device = 'mouse';
  /** commands since the last clear(), in the order they were given */
  readonly commands: CommandEvent[] = [];

  /** runs inside the browser's own event handler, the only place where sound may be unlocked and the mouse captured */
  onGesture: ((device: Device) => void) | null = null;
  /** Esc (or the system) took the mouse away */
  onLockLost: (() => void) | null = null;
  /** the window or tab lost the keyboard */
  onFocusLost: (() => void) | null = null;
  onDevice: ((d: Device) => void) | null = null;

  /** set by tests and the bot, wins over the real devices */
  script: { move?: [number, number]; look?: [number, number]; block?: boolean } | null = null;

  /** false while a script plays (?manual=1): a real pad that somebody uses next to the test must not take part. A replaced navigator.getGamepads still does */
  realPads = true;

  private keys = new Set<string>();
  private left = false; private leftEaten = false;
  /** when each mouse button went down last, in the clock of the events */
  private readonly downAt = [-1e9, -1e9, -1e9];
  private shift = false; private shiftUsed = false; private shiftAt = 0;
  private mx = 0; private my = 0; private skipMoves = 0;
  private wantLock = false; private asking = false; private had = false; private retry = 0;
  private padDown: boolean[] = new Array(17).fill(false); private padBlock = false; private flicked = false; private padIndex = -1;
  private sl = { x: 0, y: 0 }; private sr = { x: 0, y: 0 };
  private off: (() => void)[] = [];

  constructor(private el: HTMLElement) {
    const on = <K extends keyof WindowEventMap>(k: K, h: (e: WindowEventMap[K]) => void) => { window.addEventListener(k, h, { capture: true, passive: false }); this.off.push(() => window.removeEventListener(k, h, { capture: true })); };
    on('keydown', this.keydown); on('keyup', this.keyup);
    on('mousedown', this.mousedown); on('mouseup', this.mouseup); on('mousemove', this.mousemove);
    on('contextmenu', e => e.preventDefault());                       // right button is the sword
    on('auxclick', e => { if (e.button === 1) e.preventDefault(); }); // no paste, no auto-scroll, no new tab
    on('dragstart', e => e.preventDefault());
    on('blur', e => { if (e.target === window) this.lostFocus(); });  // caught on the way down, where also every panel of the hud reports that it gives the keyboard back
    const vis = () => { if (document.hidden) this.lostFocus(); }, lock = this.lockChange;
    document.addEventListener('visibilitychange', vis); document.addEventListener('pointerlockchange', lock);
    this.off.push(() => { document.removeEventListener('visibilitychange', vis); document.removeEventListener('pointerlockchange', lock); clearTimeout(this.retry); });
  }

  dispose() { for (const f of this.off) f(); this.off.length = 0; this.unlock(); }

  push(c: Command, x = 0, y = 0) { this.commands.push({ c, x, y }); }
  has(c: Command) { for (const e of this.commands) if (e.c === c) return true; return false; }
  clear() { this.commands.length = 0; }

  /** Buttons that are down right now do nothing until they are pressed again. For the click that ends a pause or starts the game. */
  swallow() {
    this.clear(); if (this.left) this.leftEaten = true; this.shiftUsed = true; this.block = false; this.downAt.fill(-1e9);
    const a = document.activeElement; if (a instanceof HTMLElement && a.closest('[data-ui]')) a.blur();   // a slider of the hud must not keep the keyboard
  }

  /* ------------------------------------------------------------ pointer lock */

  get locked() { return document.pointerLockElement === this.el; }
  /** Takes the mouse. Chrome refuses for about a second after Esc, so it keeps trying while the click still counts as a user gesture. */
  lock(tries = 9) {
    if (!this.el.requestPointerLock) return;
    this.wantLock = true; clearTimeout(this.retry);
    if (this.locked || this.asking) return;                           // several requests at once confuse Chrome's lock events
    const again = () => { this.asking = false; if (this.wantLock && !this.locked && tries > 0) this.retry = window.setTimeout(() => { if (this.wantLock) this.lock(tries - 1); }, 220); };
    this.asking = true;
    try { const p = this.el.requestPointerLock() as Promise<void> | undefined; if (p?.then) p.then(() => { this.asking = false; if (!this.wantLock) this.unlock(); }, again); else this.asking = false; } catch { again(); }
  }
  unlock() { this.wantLock = false; clearTimeout(this.retry); if (this.locked) document.exitPointerLock(); }

  private lockChange = () => {
    this.skipMoves = 2;                                               // the first deltas after a change can be a huge jump
    if (this.locked) { this.had = true; return; }
    if (this.had && this.wantLock) { this.wantLock = false; this.onLockLost?.(); }
    this.had = false;
  };

  /* ---------------------------------------------------------------- keyboard */

  private setDevice(d: Device) { if (d !== this.device) { this.device = d; this.onDevice?.(d); } }

  /** Every keyboard and mouse event tells how Shift really is, so a release that happened in another window is noticed here. */
  private syncShift(e: KeyboardEvent | MouseEvent) {
    if (this.shift && !e.shiftKey) this.shift = false;
    else if (!this.shift && e.shiftKey) { this.shift = true; this.shiftUsed = true; }
  }

  private keydown = (e: KeyboardEvent) => {
    if (inHud(e.target) && e.code !== 'F1' && e.code !== 'KeyT' && e.code !== 'Escape') return;
    if (e.code === 'F1') { e.preventDefault(); if (!e.repeat) this.push('style'); return; }
    const isShift = e.code === 'ShiftLeft' || e.code === 'ShiftRight', any = !NOT_ANY.test(e.code);
    if (!isShift) this.syncShift(e);
    if (e.metaKey || e.ctrlKey || e.altKey) return;                   // leave the browser its shortcuts
    if (e.code === 'KeyT') { e.preventDefault(); if (!e.repeat) this.push('style'); return; }   // F1 is the brightness of the screen on many laptops
    if (any) e.preventDefault();                                      // Tab, Space, quick find ...
    this.setDevice('mouse');
    if (MOVE_KEYS[e.code]) this.keys.add(e.code);                     // also on auto-repeat: a key that was held while the window had no focus comes back
    if (e.repeat) return;
    if (isShift && !this.shift) {
      this.shift = true; this.shiftUsed = false; this.shiftAt = e.timeStamp;
      const late = e.timeStamp - this.downAt[2] < CHORD ? 'heavy' : e.timeStamp - this.downAt[0] < CHORD ? 'parry' : null;
      if (late) { this.shiftUsed = true; this.push(late); }
    }
    this.onGesture?.('mouse');
    if (e.code === 'Escape') { this.push('pause'); return; }
    if (e.code === 'Digit1' || e.code === 'Numpad1') this.push('potion');
    if (e.code === 'Enter' || e.code === 'NumpadEnter' || e.code === 'Space') this.push('confirm');
    if (e.code === 'Space') this.push('retry');
    if (any) this.push('any');
  };

  private keyup = (e: KeyboardEvent) => {
    this.keys.delete(e.code);
    // macOS sends no keyup for keys let go while Cmd is down
    if (e.code === 'MetaLeft' || e.code === 'MetaRight') this.keys.clear();
    if ((e.code === 'ShiftLeft' || e.code === 'ShiftRight') && this.shift && !e.shiftKey) {
      const tap = !this.shiftUsed && (e.timeStamp - this.shiftAt) / 1000 < TAP;
      this.shift = false;
      if (tap) this.push('lock');
    } else if (e.code !== 'ShiftLeft' && e.code !== 'ShiftRight') this.syncShift(e);
  };

  private lostFocus = () => {
    this.keys.clear(); this.left = this.leftEaten = this.shift = false; this.shiftUsed = true; this.mx = this.my = 0;
    this.onFocusLost?.();
  };

  /* ------------------------------------------------------------------- mouse */

  private mousedown = (e: MouseEvent) => {
    if (inHud(e.target)) return;
    e.preventDefault(); window.focus();                               // preventDefault also keeps an embedding page from giving us the keyboard
    this.setDevice('mouse'); this.syncShift(e); this.downAt[e.button] = e.timeStamp;
    if (this.shift) this.shiftUsed = true;                            // this Shift is a modifier now
    this.onGesture?.('mouse');
    if (e.button === 0) { this.left = true; this.leftEaten = false; if (this.shift) this.push('parry'); }
    else if (e.button === 2) this.push(this.shift ? 'heavy' : 'light');
    else if (e.button === 1) this.push('switch');
    this.push('confirm'); this.push('any');
  };

  private mouseup = (e: MouseEvent) => { if (e.button === 0) this.left = this.leftEaten = false; this.syncShift(e); };

  private mousemove = (e: MouseEvent) => {
    this.syncShift(e);
    if (this.left && !(e.buttons & 1)) this.left = this.leftEaten = false;     // let go outside the window
    if (this.skipMoves > 0) { this.skipMoves--; return; }
    this.mx += clamp(e.movementX, -300, 300); this.my += clamp(e.movementY, -300, 300);
    if (Math.abs(e.movementX) + Math.abs(e.movementY) > 3) this.setDevice('mouse');
  };

  /* ----------------------------------------------------------------- gamepad */

  private poll(realDt: number) {
    if (!this.realPads && navigator.getGamepads === NATIVE_PADS) return;
    const pads = gamepads();
    // only pads whose buttons the browser knows. On others the numbers mean anything, and flight sticks or drawing tablets rest in odd places
    let p: Gamepad | null = this.padIndex >= 0 ? pads[this.padIndex] : null;
    if (!p?.connected || p.mapping !== 'standard') { p = null; this.padIndex = -1; }
    for (const q of pads) if (q?.connected && q.mapping === 'standard' && q !== p && (!p || q.buttons.some(b => b.pressed))) { p = q; this.padIndex = q.index; break; }
    if (!p) { if (this.padBlock || this.padDown.includes(true)) { this.padDown.fill(false); this.padBlock = false; } return; }

    // sticks: round dead zone, then the full range is stretched over the rest
    const stick = (ix: number, iy: number, curve: number, out: { x: number; y: number }) => {
      const x = p!.axes[ix] ?? 0, y = p!.axes[iy] ?? 0, l = Math.hypot(x, y), m = Math.pow(clamp((l - .17) / (.94 - .17), 0, 1), curve);
      out.x = l > 1e-4 ? x / l * m : 0; out.y = l > 1e-4 ? y / l * m : 0; return m;
    };
    const L = this.sl, R = this.sr, ml = stick(0, 1, 1.15, L), mr = stick(2, 3, 1.7, R);
    if (ml > .25 || mr > .25) this.setDevice('gamepad');
    if (this.device === 'gamepad') { this.move.x = L.x; this.move.y = -L.y; }
    this.look.x += R.x * CFG.camera.stick * realDt; this.look.y += R.y * CFG.camera.stick * .7 * realDt * (settings.invertY ? -1 : 1);
    if (mr > .45 && !this.flicked) { this.flicked = true; const l = Math.hypot(R.x, R.y); this.push('switch', R.x / l, -R.y / l); } else if (mr < .12) this.flicked = false;

    for (let i = 0; i < this.padDown.length; i++) {
      const b = p.buttons[i], was = this.padDown[i], now = !!b && (b.pressed || b.value > (was ? .25 : .45));
      if (now === was) continue;
      this.padDown[i] = now;
      if (i === PAD.L1) this.padBlock = now;
      if (!now) continue;
      this.setDevice('gamepad'); this.onGesture?.('gamepad');
      switch (i) {
        case PAD.A: this.push('retry'); break; case PAD.X: if (XBOX.test(p.id)) this.push('retry'); break;
        case PAD.R1: this.push('light'); break; case PAD.R2: this.push('heavy'); break; case PAD.L2: this.push('parry'); break;
        case PAD.R3: this.push('lock'); break; case PAD.UP: this.push('potion'); break; case PAD.SELECT: this.push('pause'); break;
        case PAD.START: this.push('style'); continue;                 // changing the style never counts as "press any button"
      }
      this.push('any');
    }
  }

  /** short shake of the gamepad, silent without one */
  rumble(strong: number, weak: number, ms: number) {
    if (this.device !== 'gamepad' || this.padIndex < 0) return;
    const p = gamepads()[this.padIndex] as (Gamepad & { vibrationActuator?: { playEffect?(t: string, o: object): Promise<unknown> } }) | null | undefined;
    p?.vibrationActuator?.playEffect?.('dual-rumble', { duration: ms, strongMagnitude: clamp(strong, 0, 1), weakMagnitude: clamp(weak, 0, 1) })?.catch?.(() => {});
  }

  /** once per displayed frame, before the simulation */
  update(realDt: number) {
    let x = 0, y = 0;
    for (const k of this.keys) { const d = MOVE_KEYS[k]; if (d) { x += d[0]; y += d[1]; } }
    const l = Math.hypot(x, y); this.move.x = l > 0 ? x / l : 0; this.move.y = l > 0 ? y / l : 0;
    const turn = CFG.camera.mouse * settings.mouse; this.look.x = this.mx * turn; this.look.y = this.my * turn * (settings.invertY ? -1 : 1); this.mx = this.my = 0;
    this.poll(realDt);
    // After Shift + left button the button may stay down: the parry comes first, then the shield goes up. The player's states sort that out.
    this.block = (this.left && !this.leftEaten) || this.padBlock;
    const s = this.script;
    if (s) {
      if (s.move) { const m = Math.max(1, Math.hypot(s.move[0], s.move[1])); this.move.x = s.move[0] / m; this.move.y = s.move[1] / m; }
      if (s.look) { this.look.x += s.look[0]; this.look.y += s.look[1]; s.look = undefined; }
      if (s.block !== undefined) this.block = s.block;
    }
  }
}
