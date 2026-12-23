/** The bars of the retro hud: player, boss, potions, hints, built from widgets that are only drawn again when their signature changes. */
import { CFG } from '../../core/config';
import { seg } from '../anim';
import { HINT, LESSONS, TEXT } from '../controls';
import type { HudState } from '../state';
import { bar, barWidth, binding, part, type C2D } from './draw';
import { ARCADE } from './fonts';
import { DIM, GOLD, GOLD2, HOT, TINY, WHITE } from './inks';
import { canvas, ctx, dither, flat, ink, measure, pixelsOf, sprite } from './pixels';
import { BOLT, FLASK, HEART, KNIGHT, MACE, OSWALD, PAL, RETICLE, STARS } from './sprites';

const K = PAL.k, FPS = 30;
/** Cells of the bars and their width. One cell of health is one full blow, 21 light hits fell Oswald. The block of the player stays narrow, so that Oswald's crown is free when he stands close */
const HP_CELLS = 8, HP_W = 8, STAMINA_CELLS = 16, STAMINA_W = 3, BOSS_CELLS = 21, SIGN = 14;
const NAME = CFG.boss.name.toUpperCase();

const frame = (t: number, fps = FPS) => Math.floor(t * fps);
/** a rattle by whole pixels that dies away after n frames */
const rattle = (t: number, n: number, amp: number) => { const k = frame(t); return k < n ? Math.round(Math.sin(k * 2.4) * amp * (1 - k / n)) : 0; };
/** slides in from outside: rest of the way in pixels */
const slideIn = (t: number, time: number, way: number) => { const k = seg(frame(t) / FPS, 0, time); return Math.round((1 - k) ** 2 * way); };
/** the frame of the portrait: gold, with a dithered sky behind the helm */
const portrait = (above: string, below: string) => {
  const cv = canvas(30, 30), c = ctx(cv), rect = (k: string, X: number, Y: number, a: number, b: number) => { c.fillStyle = k; c.fillRect(X, Y, a, b); };
  rect(K, 1, 0, 28, 30); rect(K, 0, 1, 30, 28); rect(PAL.y, 1, 1, 28, 28); rect(PAL.Y, 1, 1, 27, 1); rect(PAL.Y, 1, 1, 1, 27);
  rect(PAL.g, 2, 28, 27, 1); rect(PAL.g, 28, 2, 1, 27); rect(K, 2, 2, 26, 26);
  for (let j = 0; j < 24; j++) for (let i = 0; i < 24; i++) rect(dither(i, j, 1 - j / 24) ? above : below, 3 + i, 3 + j, 1, 1);
  return cv;
};
/** a value from a list of key frames, the last one stays */
const keys = (list: readonly number[], k: number) => list[Math.max(0, Math.min(list.length - 1, k))];

/** A picture with its own rectangle. Changed pictures are wiped first, all of them, and then painted, so neighbours that slide together do not
 *  wipe each other. */
class Widget {
  private x = 0; private y = 0; private w = 0; private h = 0; private sig = '';
  constructor(private readonly c: C2D, private readonly queue: (() => void)[]) {}
  reset(): void { this.sig = ''; this.w = 0; }
  /** does nothing while the signature stays the same. An empty one hides the widget */
  draw(sig: string, x: number, y: number, w: number, h: number, paint: () => void): void {
    if (sig === this.sig) return; const c = this.c; this.sig = sig; if (this.w) c.clearRect(this.x, this.y, this.w, this.h); this.w = 0; if (!sig) return;
    this.x = x; this.y = y; this.w = w; this.h = h; this.queue.push(() => { c.save(); c.beginPath(); c.rect(x, y, w, h); c.clip(); paint(); c.restore(); });
  }
}

/** colour of the liquid in the flask: r = rows from the bottom, of n, i = column. Bright surface with a glint, dark sides */
const liquid = (r: number, n: number, i: number, bub: number): string => {
  if (r === n - 1) return i % 5 === (bub & 3) ? '#fffbe8' : '#ffd060';
  if (r === n - 2) return '#ff9040';
  return i < 5 || i > 15 ? '#a01028' : r > n * 0.45 ? '#f03c30' : i < 9 ? '#d82434' : '#b81430';
};

export class FightHud {
  private W = 480; private H = 270;
  private readonly queue: (() => void)[] = []; private readonly w: Record<'portrait' | 'life' | 'stamina' | 'danger' | 'boss' | 'potion' | 'hint', Widget>;
  /** measures of the boss bar for this screen width */
  private bb = { cw: 13, bw: 0, name: 0, tight: false, x: 0, w: 0, nx: 0 };
  private hb = { x: 0, y: 0, w: 0 };
  private readonly night = portrait('#1c2470', '#5038a8'); private readonly alarm = portrait('#8a1030', '#d02838');
  private readonly knight = sprite(KNIGHT); private readonly knightHit = flat(this.knight, '#fff');
  private readonly knightDead = sprite(KNIGHT, {
    s: '#2c2838', S: '#484458', t: '#6c6880', T: '#9894a8', W: '#b0acc0', r: '#241c30', R: '#3c3448', e: '#544c60'
  });
  private readonly oswald = sprite(OSWALD); private readonly oswaldHit = flat(this.oswald, '#fff');
  private readonly oswaldRage = sprite(OSWALD, { r: '#ff2010', R: '#ff6030', e: '#ffd060', E: '#ffffff' });
  private readonly oswaldDead = sprite(OSWALD, { r: K, R: K, e: K, E: K, y: '#8c6428', Y: '#b08838', W: '#c8a860', G: '#6c4018' });
  private readonly mace = sprite(MACE); private readonly maceHit = flat(this.mace, '#fff');
  private readonly flask = sprite(FLASK, { i: '#2a1c48' }); private readonly inside = pixelsOf(FLASK, 'i');
  private readonly flaskGrey = sprite(FLASK, {
    i: '#28243a', D: '#9894a8', C: '#6c6880', u: '#585470', y: '#8c8494', Y: '#b0a8b8', G: '#605868', g: '#403848', N: '#706878', n: '#484050',
    L: '#908898'
  });
  private readonly heart = sprite(HEART); private readonly heartHit = flat(this.heart, '#fff'); private readonly bolt = sprite(BOLT); private readonly boltOut = flat(this.bolt, '#ff4838');
  private readonly reticle = sprite(RETICLE); private readonly stars = STARS.map(s => sprite({ full: s }));

  constructor(private readonly c: C2D) {
    const w = () => new Widget(c, this.queue); this.w = { portrait: w(), life: w(), stamina: w(), danger: w(), boss: w(), potion: w(), hint: w() };
  }

  layout(W: number, H: number): void {
    this.W = W; this.H = H; for (const w of Object.values(this.w)) w.reset();
    const cw = Math.max(5, Math.min(W < 560 ? 11 : 13, Math.floor((W - 177) / BOSS_CELLS) - 1)), bw = barWidth(BOSS_CELLS, cw),
      name = measure(ARCADE, NAME) + 2, tight = name > bw + 4, bx = Math.round((W - bw) / 2);
    // the picture must not reach into that of the flask
    const x = Math.max(62, tight ? Math.round((W - Math.max(bw + 60, name + 8)) / 2) : bx - 30), nx = tight ? Math.max(x + 1, Math.round((W - name) / 2)) : bx + 3, right = Math.min(W, Math.max(bx + bw + (tight ? 30 : 46), nx + name + 2));
    this.bb = { cw, bw, name, tight, x, w: right - x, nx };
    // lower right, beside the mace of the boss bar where the longest lesson has room, otherwise above it
    const w = 5 + Math.max(...[TEXT.locked, ...LESSONS.map(l => l.text)].map(t => measure(ARCADE, t.toUpperCase()) + 2), ...LESSONS.flatMap(l => [l.mouse, l.gamepad].map(g => binding(null, g, 0, 0))));
    this.hb = { x: W - w, y: right + w <= W ? H - 33 : H - 77, w };
  }

  update(s: HudState): void {
    const fight = s.flow === 'fight', end = s.flow === 'victory' || s.flow === 'defeat', t = fight ? s.fightT : 99;
    this.drawPlayer(s, fight || (end && s.endT < 1.4), t); this.drawBoss(s, fight || (end && s.endT < (s.won ? 2.6 : 1.4)), t, end && s.won ? s.endT : 0);
    this.drawPotion(s, fight || (end && s.endT < 1.4), t); this.drawHint(s, fight);
    for (const paint of this.queue) paint(); this.queue.length = 0;
  }

  /** upper right: portrait, life, stamina */
  private drawPlayer(s: HudState, on: boolean, t: number): void {
    const { c, W, w } = this, y = 4;
    if (!on) { for (const k of ['portrait', 'life', 'stamina', 'danger'] as const) w[k].draw('', 0, 0, 0, 0, () => {}); return; }
    const life = s.hp.value, low = life > 0 && life < 0.3, blink = low && frame(s.time, life < 0.15 ? 9 : 6) % 2 === 1,
      hit = s.hurtT < 0.32 && !s.paused ? frame(s.hurtT) : -1, tired = Math.min(s.exhaustedT, s.brokenT), ex = tired < 0.8 ? frame(tired, 15) : -1,
      exOn = ex >= 0 && ex % 2 === 0;
    // everything slides in together and rattles together. x1 = right end of both bars
    const dx = slideIn(t, 0.4, 70) + (hit >= 0 ? rattle(s.hurtT, 9, 3) : 0), dy = hit >= 0 ? rattle(s.hurtT + 0.05, 9, 2) : 0, x1 = W - 38 + dx,
      at = `${dx},${dy},`, tick = frame(s.time, 10) % 2, red = blink || hit >= 0;
    w.portrait.draw(`${at}${red},${hit},${life <= 0}`, x1 + 3, y - 1, 38, 36, () => {
      c.drawImage(red ? this.alarm : this.night, x1 + 4, y + 1 + dy);
      c.drawImage(life <= 0 ? this.knightDead : hit >= 0 && hit % 2 === 0 ? this.knightHit : this.knight, x1 + 7, y + 4 + dy + (hit >= 0 ? 1 : 0));
    });
    const lw = barWidth(HP_CELLS, HP_W), sw = barWidth(STAMINA_CELLS, STAMINA_W), full = HP_CELLS * HP_W, lost = (l: boolean) => (l && tick ? 'flash' : 'ghost');
    // the heart beats faster as life runs out
    const beat = low ? frame(s.time, life < 0.15 ? 9 : 6) % 2 : 0;
    w.life.draw(`${at}${Math.round(life * full)},${Math.round(s.hp.ghost * full)},${blink},${s.hp.trailing && tick},${beat}`, x1 - lw - SIGN - 4, y + 1, lw + SIGN + 7, 19, () => {
      bar(c, {
        x: x1 - lw, y: y + 6 + dy, n: HP_CELLS, w: HP_W, h: 8, value: life, ghost: s.hp.ghost, kind: 'hp', from: 'right', lost: lost(s.hp.trailing),
        lit: blink
      });
      c.drawImage(blink ? this.heartHit : this.heart, x1 - lw - SIGN, y + 6 + dy - beat);
    });
    const st = s.stamina, all = STAMINA_CELLS * STAMINA_W;
    w.stamina.draw(`${at}${Math.round(st.value * all)},${Math.round(st.ghost * all)},${ex},${st.trailing && tick}`, x1 - sw - SIGN - 4, y + 20, sw + SIGN + 7, 13, () => {
      const sx = x1 - sw - (ex >= 0 ? Math.abs(rattle(tired, 12, 3)) : 0); // away from the portrait, never into it
      bar(c, {
        x: sx, y: y + 23, n: STAMINA_CELLS, w: STAMINA_W, h: 6, value: st.value, ghost: st.ghost, kind: 'stamina', from: 'right', lost: lost(st.trailing),
      });
      if (exOn) {
        c.globalCompositeOperation = 'source-atop'; c.globalAlpha = 0.75; c.fillStyle = '#ff4838'; c.fillRect(sx - 3, y + 20, sw + 6, 12);
        c.globalAlpha = 1; c.globalCompositeOperation = 'source-over';
      }
      c.drawImage(exOn ? this.boltOut : this.bolt, sx - SIGN, y + 21);
    });
    w.danger.draw(low && !blink ? at + 'd' : '', x1 - 70, y + 33, 73, 13, () => {
      const d = ink(ARCADE, 'DANGER!', HOT); c.drawImage(d, x1 - d.width + 1, y + 34);
    });
  }

  /** bottom centre: his helm, 21 cells, the head of his mace, the name above */
  private drawBoss(s: HudState, on: boolean, t: number, won: number): void {
    const { c, W, H } = this, { cw, bw, name, tight, x, w, nx } = this.bb, y = H - 49, h = 49; if (!on) { this.w.boss.draw('', 0, 0, 0, 0, () => {}); return; }
    const life = s.boss.value, k = s.bossHitT < 0.3 && !s.paused ? frame(s.bossHitT) : -1, white = k >= 0 && k < 4 && k % 2 === 0, dead = life <= 0,
      rage = !dead && s.rage && frame(s.time, 5) % 2 === 0;
    // the entrance: helm and mace drop on the bar, the name is typed, the cells light up one by one
    const lit = Math.min(BOSS_CELLS, Math.max(0, frame(t - 0.7, 20))) / BOSS_CELLS, letters = Math.min(NAME.length, Math.max(0, frame(t - 0.5, 26))),
      drop = t < 0.6 ? Math.round((1 - frame(t) / 18) ** 2 * 48) : t < 0.72 ? -2 : 0, rise = slideIn(t - 0.15, 0.55, 34);
    const age = s.dealt > 0 && s.bossHitT < 1.9 ? Math.min(12, frame(s.bossHitT)) : -1,
      shown = age >= 0 && !(s.bossHitT > 1.6 && frame(s.bossHitT, 15) % 2), ghost = s.boss.trailing ? frame(s.time, 10) % 2 : 0,
      sink = Math.floor(Math.max(0, won - 1.6) * 40);
    const key = `${Math.round(life * bw)},${Math.round(s.boss.ghost * bw)},${k},${lit},${letters},${drop},${rise},${rage},${dead}`
      + `,${shown ? age : -1},${shown ? s.dealt : 0},${ghost},${sink}`;
    this.w.boss.draw(key, x, y, w, h, () => {
      const x0 = Math.round((W - bw) / 2), bx = x0 + rattle(s.bossHitT, 8, 2), by = y + 32 + sink;
      bar(c, {
        x: bx, y: by + rise, n: BOSS_CELLS, w: cw, h: 8, value: Math.min(life, lit), ghost: Math.min(s.boss.ghost, lit), kind: 'boss', from: 'left',
        lost: ghost ? 'flash' : 'ghost'
      });
      c.drawImage(white ? this.maceHit : this.mace, bx + bw - 1, by - 7 + Math.round(drop * 0.7));
      c.drawImage(dead ? this.oswaldDead : white ? this.oswaldHit : rage ? this.oswaldRage : this.oswald, bx - 27, by - 12 + drop);
      // on a narrow screen the name is longer than the bar: it moves above the crown and leaves the row over the bar to the number
      if (letters) c.drawImage(ink(ARCADE, NAME.slice(0, letters), GOLD), nx, by - (tight ? 26 : 15));
      if (shown) {
        const n = ink(ARCADE, String(Math.round(s.dealt)), s.dealt >= 200 ? HOT : WHITE), hop = keys([0, -2, -4, -4, -3, -1, 0, 0, -1, -1, 0], age);
        if (tight) c.drawImage(n, x0 + bw - 3 - n.width, by - 14 + (hop >> 1));
        else c.drawImage(n, Math.min(x + w - n.width, Math.max(x0 + bw + 21 - n.width, x0 + name + 7)), by - 17 + hop);
      }
    });
  }

  /** lower left: the flask empties and is tipped to drink */
  private drawPotion(s: HudState, on: boolean, t: number): void {
    const { c, H } = this, w = 62, h = 48, x = 0, y = H - h - 3, tip = s.drinkT < 1.3 ? frame(s.drinkT, 15) : -1,
      heal = s.healT < 0.8 ? frame(s.healT, 15) : -1, no = s.emptyT < 0.4 ? frame(s.emptyT) : -1, bub = s.potions ? frame(s.time, 5) % 12 : 0,
      slide = slideIn(t, 0.4, 56);
    this.w.potion.draw(on ? `${s.potions},${tip},${heal},${no},${bub},${slide},${s.device}` : '', x, y, w, h, () => {
      const full = s.potions > 0, lift = tip >= 0 ? keys([2, 0, -4, -8, -10, -10, -9, -10, -10, -9, -10, -8, -5, -2, 1, 0], tip) : 0,
        fx = x + 8 - slide + (no >= 0 ? rattle(s.emptyT, 10, 3) : 0), fy = y + 18 + lift,
        dot = (k: string, i: number, j: number, a = 1, b = 1) => { c.fillStyle = k; c.fillRect(fx + i, fy + j, a, b); };
      c.drawImage(full || heal >= 0 ? this.flask : this.flaskGrey, fx, fy);
      // the liquid from the bottom up: dark sides, bright surface, bubbles
      const top = 13, bottom = 24, rows = s.potions ? 3 + Math.round(s.potions / Math.max(1, s.maxPotions) * (bottom - top - 2)) : 0;
      for (const [i, j] of this.inside) {
        const r = bottom - j; if (r >= rows) continue;
        dot(liquid(r, rows, i, bub), i, j);
      }
      if (rows > 3) dot('#ffd890', 8 + (bub % 3) * 2, bottom - Math.min(rows - 3, bub % 6 + 1));
      if (rows > 6) dot('#ffd890', 13 - (bub % 2), bottom - ((bub + 3) % 6) - 1);
      if (full) { dot('#ffe8e0', 5, 15, 1, 5); dot('#ffe8e0', 6, 14, 1, 2); }
      if (heal >= 0 && heal < 10) for (let i = 0; i < 5; i++) {
        const a = i * 2.4 + 1, r = 6 + heal * 1.4, st = this.stars[(heal + i) % 3];
        c.drawImage(st, Math.round(fx + 10 + Math.cos(a) * r - st.width / 2), Math.round(fy + 17 + Math.sin(a) * r * 0.8 - heal - st.height / 2));
      }
      const hop = heal >= 0 ? keys([-4, -5, -3, -1, 0], heal) : 0; c.drawImage(ink(ARCADE, 'x', full ? GOLD : DIM), x + 30, y + 37);
      c.drawImage(ink(ARCADE, String(s.potions), full ? GOLD2 : DIM), x + (full ? 39 : 40), y + (full ? 27 : 36) + hop);
      part(c, HINT.potion[s.device], x + 41, y + 14);
    });
  }

  /** what nobody guesses, one line at a time. The first tap of the lock is answered by the sign of the lock */
  private drawHint(s: HudState, fight: boolean): void {
    const { c, hb: { x, y, w } } = this, l = fight ? LESSONS[s.lesson] : undefined, done = l?.id === 'lock' && s.locked && s.lessonOut < 9, on = !!l && (s.lessonOut > 9 || s.lessonOut < (done ? 1.5 : 0.35)),
      k = on ? Math.min(6, frame(s.lessonT, 20)) : 0, tick = done ? Math.min(9, frame(s.lockT, 20)) : -1,
      out = on && s.lessonOut < 9 ? frame(done ? Math.max(0, s.lessonOut - 1) : s.lessonOut, 15) % 2 : 0;
    this.w.hint.draw(on && !out ? `${l.id}${s.device}${k}${tick}` : '', x, y, w, 28, () => {
      const end = x + w - 4 + keys([w, 60, 24, 6, -2, 0], k), t = ink(ARCADE, (done ? TEXT.locked : l!.text).toUpperCase(), done ? GOLD : WHITE); c.drawImage(t, end - t.width, y + 17);
      if (done) { if (tick % 2) c.drawImage(this.reticle, end - 12, y + 3); } else { const g = l![s.device]; binding(c, g, end - binding(null, g, 0, 0), y + 3, TINY); }
    });
  }
}
