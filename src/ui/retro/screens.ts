/** Everything of the retro hud that lies over the whole picture: title, entrance, call-outs, end of the fight, pause, swap. */
import { ENDING } from '../../core/config.ending';
import { HINT, LEGEND, TEXT } from '../controls';
import { CELLS, ITEMS, type Item } from '../menu';
import type { HudState } from '../state';
import { binding, controls, iconLine, panel, part, smallPrint, veil, wrapped, type C2D } from './draw';
import { ARCADE, GOTHIC, GOTHIC_S, SMALL, type BitFont } from './fonts';
import { DIM, GOLD, GOLD2, HOT, HOT2, ICE2, LOGO, LOSE, PLAIN, PRINT, SUB, TAG, TINY, WHITE, WIN } from './inks';
import { bits, canvas, ctx, ink, measure, sprite, type Cv, type Ink } from './pixels';
import { PAL, POINTER, STARS } from './sprites';

const K = PAL.k, FPS = 20;
const frame = (t: number, fps = FPS) => Math.floor(t * fps);
const keys = (list: readonly number[], k: number) => list[Math.max(0, Math.min(list.length - 1, k))];
/** letters that fall one after the other */
interface Letters { w: number; list: { cv: Cv; x: number }[] }
/** a picture without the empty rows above and below */
interface Trim { cv: Cv; top: number; h: number }
/** a picture and where it stands */
interface Placed { cv: Cv; x: number; y: number }
/** where everything of the title stands */
interface Title { logo: Placed; sub: Placed; pad: Placed; kbm: Placed; pair: boolean; credits: Placed; press: Placed[] }

/** places of an entry of the pause window that react to the pointer: the whole row, its meter, the arrows beside its word */
export type Spot = Item | `${Item}.slide` | `${Item}.-1` | `${Item}.1`;
/** seconds since the words of the end began */
const wordT = (s: HudState) => s.endT - ENDING[s.won ? 'victory' : 'defeat'].words;

export class Screens {
  private W = 480; private H = 270; private sig = '-'; private plan: Title | null = null; private seen = 0;
  private readonly stars = STARS.map(s => sprite({ full: s })); private readonly pointer = sprite(POINTER); private readonly cores = new WeakMap<Cv, Cv>();
  private words: Record<'win' | 'lose', Letters> | null = null; private drips: { x: number; y: number; len: number; wait: number; w: number }[] = [];
  private crest: { x: number; y: number }[] = [];

  /** put tells the theme where a spot of the pause window lies, in game pixels */
  constructor(private readonly c: C2D, private readonly put: (what: Spot, x: number, y: number, w: number, h: number) => void) {}
  layout(W: number, H: number): void { this.W = W; this.H = H; this.sig = '-'; this.plan = null; }

  /** the large pictures are made while the game loads, otherwise the first pause or swap would stutter */
  warm(): void {
    const { win, lose } = this.spelled(); this.crest = this.edge(win, 1); this.drips = this.feet(lose); this.core(this.titlePlan().logo.cv);
    for (const dev of ['kbm', 'pad'] as const) for (const fit of ['words', 'signs', 'least'] as const) controls(dev, fit);
    ink(GOTHIC, 'Fight!', WIN); ink(ARCADE, TEXT.paused.toUpperCase(), GOLD2);
  }
  private spelled() { return (this.words ??= { win: this.spell(TEXT.victory, WIN), lose: this.spell(TEXT.defeat, LOSE) }); }
  private trim(cv: Cv): Trim {
    const d = bits(cv).data, used = (y: number) => { for (let x = 0; x < cv.width; x++) if (d[(y * cv.width + x) * 4 + 3]) return true; return false; };
    let a = 0, b = cv.height; while (a < b && !used(a)) a++; while (b > a && !used(b - 1)) b--; return { cv, top: a, h: b - a };
  }

  update(s: HudState): void {
    const { c, W, H } = this, f = s.flow, title = f === 'title', left = !title && s.prev === 'title' && f !== 'loading' && s.flowT < 0.35,
      end = f === 'victory' || f === 'defeat' || f === 'retry_prompt', intro = f === 'intro', fight = f === 'fight';
    const beam = intro ? Math.min(20, frame(s.flowT, 40)) : fight ? Math.max(0, 20 - frame(s.fightT, 40)) : 0,
      go = fight && !s.paused && s.fightT > 0.1 && s.fightT < 1.1, parry = !s.paused && s.parryT < 0.8, broken = !s.paused && s.brokenT < 0.9, open = s.openT < 0.6, swap = s.swapT < 0.2, m = s.menu,
      name = s.swapT < 1.5 || !!s.wish, ask = intro && s.askT < s.askFor;
    const sig = [
      title ? `t${frame(s.flowT)}${s.device}` : left ? `l${frame(s.flowT, 30)}` : '', beam ? `b${beam}` : '', intro && s.prev === 'title' ? `i${Math.min(110, frame(s.flowT, 24))}` : '',
      ask ? `a${frame(s.askT, 5) % 2}${s.device}` : '', end ? `e${Math.max(0, frame(wordT(s)))}${s.device}${f === 'retry_prompt' ? frame(s.flowT) : ''}` : '', go ? `g${frame(s.fightT)}` : '',
      parry ? `p${frame(s.parryT)}` : broken ? `k${frame(s.brokenT)}` : '', open ? `o${frame(s.openT)}` : '',
      s.paused ? `z${m.at}${m.canRestart}${s.device}${ITEMS.map(i => (m.options(i).length ? m.chosen(i) : i === 'volume' || i === 'mouse' ? m.number(i) : '')).join()}${frame(s.pausedT, 3) % 2}${Math.min(5, frame(s.pausedT, 30))}` : '',
      swap ? `s${frame(s.swapT, 30)}` : '', name ? `n${s.wish ? `${s.wish}${frame(s.wishT, 3) % 4}` : frame(s.swapT)}` : '',
    ].join('|');
    if (sig === this.sig) return; this.sig = sig; c.clearRect(0, 0, W, H);
    if (beam) { this.fill('#000', 0, 0, W, beam); this.fill('#000', 0, H - beam, W, beam); }
    if (ask) this.skip(s); else if (intro && s.prev === 'title' && !s.paused) this.typed(TEXT.place.toUpperCase(), s.flowT);
    if (title) this.title(s, s.flowT); else if (left) this.leave(s); if (end && !s.paused) this.banner(s); if (go) this.fight(s.fightT - 0.1);
    if (parry) this.callout(['PARRY!'], ICE2, s.parryT); else if (broken) this.callout(['GUARD', 'BREAK!'], HOT2, s.brokenT);
    if (open) this.blinds(1 - frame(s.openT) / (0.6 * FPS)); if (s.paused) this.pause(s); if (swap) this.tube(frame(s.swapT, 30)); else if (name) this.caption(s);
  }

  private fill(k: string, x: number, y: number, w: number, h: number): void { this.c.fillStyle = k; this.c.fillRect(x, y, w, h); }
  private centre(cv: Cv, y: number, dx = 0): void { this.c.drawImage(cv, Math.round((this.W - cv.width) / 2) + dx, y); }

  /* ------------------------------------------------------------------ title */

  /**
   * The letters stand above the crown of the man himself, the controls at his sides, the small print at the bottom. He takes .38 of the height and stands a little left of the middle, therefore the wider
   * window lies on the right. The picture has 180 to 280 lines, as the window of the browser wants it: the letters and the credits get smaller before anything touches. A narrow window shows one device after the other.
   */
  private titlePlan(): Title {
    if (this.plan) return this.plan; const { W, H } = this, low = H < 262, tall = H > W, edge = low ? 2 : 4, pad = controls('pad', 'least', low), kbm = controls('kbm', 'least', low), h = kbm.height,
      pair = !tall && W - pad.width - kbm.width - 2 * edge >= 0.38 * H, from = pair ? edge + pad.width : 0, to = tall ? W : W - edge - kbm.width, mid = (from + to) >> 1;
    const place = (f: BitFont, text: string, look: Ink, y: number, x = W >> 1): Placed & { foot: number } => { const p = this.trim(ink(f, text, look)); return { cv: p.cv, x: x - (p.cv.width >> 1), y: y - p.top, foot: y + p.h }; };
    const { title, subtitle } = TEXT, logo = place(GOTHIC, title, LOGO, edge), name = place(GOTHIC, title, WIN, edge, mid), sub = (y: number, x?: number) => place(GOTHIC_S, subtitle, SUB, y, x), tag = (y: number) => place(SMALL, subtitle.toUpperCase(), TAG, y, mid),
      heads = [[logo, sub(logo.foot - 2)], [logo, tag(logo.foot + 1)], [name, sub(0).cv.width + 6 <= to - from ? sub(name.foot, mid) : tag(name.foot + 2)]],
      prints = [TEXT.credits, TEXT.creditsShort].map(t => smallPrint(t.map(l => l.replace(/[\u201c\u201d]/g, '"')), W - 8, PRINT, low ? 7 : 8));
    // the first head and the first small print that leave room for the windows between them
    let head = heads[2], print = prints[1], y = 0;
    for (const [i, j] of [[0, 0], [0, 1], [1, 1], [2, 1]]) {
      head = heads[i]; print = prints[j]; const foot = Math.max(...head.map(p => p.foot)), room = H - edge - print.height - 2 - h;
      // only what reaches over a window from above pushes it down
      const top = Math.max(edge, ...head.filter(p => p.x + p.cv.width + 3 > to || (pair && p.x - 3 < from)).map(p => p.foot + (p === logo ? -3 : 2)));
      y = tall ? foot + 10 : Math.min(room, foot + 5); if (tall || room >= top) break;
    }
    const line = H - edge - print.height, words = TEXT.press.toUpperCase(), one = ink(ARCADE, words, GOLD), rows = one.width + 4 <= to - from ? [one] : words.split(/ (?=\S+$)/).map(l => ink(ARCADE, l, GOLD));
    return (this.plan = {
      logo: head[0], sub: head[1], pair, pad: { cv: pad, x: pair ? edge : tall ? (W - pad.width) >> 1 : W - edge - pad.width, y }, kbm: { cv: kbm, x: tall ? (W - kbm.width) >> 1 : to, y },
      credits: { cv: print, x: (W - print.width) >> 1, y: line }, press: rows.map((cv, i) => ({ cv, x: mid - (cv.width >> 1), y: line - 2 - (rows.length - i) * 10 })),
    });
  }

  /** everything arrives within a second */
  private title(s: HudState, t: number): void {
    const { c, W, H } = this, p = this.titlePlan(), k = frame(t), drop = keys([-90, -70, -48, -28, -12, 4, -3, 0], k), put = (o: Placed, dx = 0, dy = 0) => c.drawImage(o.cv, o.x + dx, o.y + dy), { cv, x, y } = p.logo; this.seen = t;
    veil(c, 0, 0, W, Math.round(H * 0.34), 0.7, 0); veil(c, 0, H - 40, W, 40, 0, 0.8);
    if (k > 9) put(p.sub); put(p.logo, 0, drop); this.shine(cv, x, y + drop, t % 3.6);
    // sparks where the light catches the gold
    if (k > 14) for (let i = 0; i < 4; i++) {
      const ph = frame(t, 10) + i * 11, a = ph % 23;
      if (a < 6) {
        const st = this.stars[keys([0, 1, 2, 2, 1, 0], a)], r = Math.floor(ph / 23) * 13 + i * 47;
        c.drawImage(st, x + 12 + r * 31 % (cv.width - 24) - (st.width >> 1), Math.max(0, y) + 6 + r * 17 % Math.max(1, cv.height - 24) - (st.height >> 1));
      }
    }
    // both devices, or first the one in his hands and now and then the other
    const late = Math.max(0, k - 10), page = late % 220, first = page < 130, away = (n: number) => Math.round((1 - Math.min(1, n / 7)) ** 2 * W * 0.5);
    if (k > 10) { if (p.pair) { put(p.pad, -away(late)); put(p.kbm, away(late)); } else put((s.device === 'mouse') === first ? p.kbm : p.pad, away(first ? page : page - 130)); }
    if (k > 16) { put(p.credits); if (k % 20 < 14) for (const l of p.press) put(l); }
  }

  /** the title is torn into strips when the fight begins */
  private leave(s: HudState): void {
    const { c, W, H } = this, q = Math.round(Math.min(1, frame(s.flowT, 30) / 9) * W); c.save(); c.beginPath();
    for (let y = 0; y < H; y += 8) c.rect(y % 16 ? -q : q, y, W, 8); c.clip(); this.title(s, this.seen); c.restore();
  }

  /** a band of light that runs over a picture */
  private shine(cv: Cv, x: number, y: number, t: number): void {
    const q = t / 0.6; if (q > 1) return; const b = canvas(cv.width, cv.height), g = ctx(b), X = Math.round(q * (cv.width + 40)) - 20;
    g.fillStyle = '#fff'; for (let j = 0; j < cv.height; j++) g.fillRect(X - (j >> 1), j, 7, 1);
    g.globalCompositeOperation = 'destination-in'; g.drawImage(this.core(cv), 0, 0); this.c.drawImage(b, x, y);
  }
  /** a picture without its dark outlines */
  private core(cv: Cv): Cv {
    let o = this.cores.get(cv); if (o) return o; const im = bits(cv), d = im.data;
    for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] < 330) d[i + 3] = 0;
    o = canvas(cv.width, cv.height); ctx(o).putImageData(im, 0, 0); this.cores.set(cv, o); return o;
  }

  /* ----------------------------------------------------- entrance and fight */

  private typed(text: string, t: number): void {
    const n = frame(t - 0.6, 24);
    if (n > 0 && t < 4.6) this.c.drawImage(ink(ARCADE, text.slice(0, n), WHITE), Math.round((this.W - measure(ARCADE, text)) / 2), this.H - 14);
  }

  /** the entrance ends when a button is pressed twice. The question stands in the black bar */
  private skip(s: HudState): void {
    const { c, W, H } = this, t = ink(ARCADE, TEXT.skip.toUpperCase(), frame(s.askT, 5) % 2 ? WHITE : GOLD), x = W - 8 - t.width, p = HINT.any[s.device];
    c.drawImage(t, x, H - 14); part(c, p, x - 5 - part(null, p, 0, 0), H - 16);
  }

  /** at the upper edge, where it covers nobody */
  private fight(t: number): void {
    const { c, W } = this, k = frame(t), cv = ink(GOTHIC, 'Fight!', WIN), z = keys([2, 1.5, 1], k), w = Math.round(cv.width * z); if (k > 14 && k % 2) return;
    c.imageSmoothingEnabled = false; c.drawImage(cv, Math.min(Math.round((W - w) / 2), W - 134 - w), 4, w, Math.round(cv.height * z)); // the bars of the player take 127
  }

  /** under the bars of the player, whom it concerns, and beside the fighters. Jumps in from the right and blinks out */
  private callout(lines: readonly string[], look: Ink, t: number): void {
    const k = frame(t); if (k >= 12 && k % 2) return;
    lines.forEach((l, i) => { const cv = ink(ARCADE, l, look); this.c.drawImage(cv, this.W - 5 - cv.width + keys([60, 24, 6, -4, 0], k - i), 50 + i * 18); });
  }

  private blinds(q: number): void { const n = 8, h = Math.ceil(this.H / n); for (let i = 0; i < n; i++) this.fill('#000', 0, i * h, this.W, Math.ceil(h * q)); }

  /* ------------------------------------------------------- end of the fight */

  private spell(text: string, look: Ink): Letters {
    const list: Letters['list'] = []; let x = 0;
    for (const c of text) { if (c === ' ') { x += GOTHIC.space; continue; } list.push({ cv: ink(GOTHIC, c, look), x }); x += GOTHIC.g[c][1] + 1; }
    const last = list[list.length - 1]; return { w: last.x + last.cv.width, list };
  }

  /** the highest (dir 1) or lowest (dir -1) coloured pixel in every column of a word that has one */
  private edge(L: Letters, dir: 1 | -1): { x: number; y: number }[] {
    const w = L.w, n = GOTHIC.h + 6, all = canvas(w, n), c = ctx(all), o: { x: number; y: number }[] = []; for (const l of L.list) c.drawImage(this.core(l.cv), l.x, 0);
    const d = bits(all).data;
    for (let x = 0; x < w; x++) { let y = dir > 0 ? 0 : n - 1; while (y >= 0 && y < n && !d[(y * w + x) * 4 + 3]) y += dir; if (y >= 0 && y < n) o.push({ x, y }); }
    return o;
  }

  /** where blood can gather: columns whose lowest coloured pixel is near the foot of the letters */
  private feet(L: Letters): Screens['drips'] {
    const o: Screens['drips'] = []; let next = 3;
    for (const { x, y } of this.edge(L, -1)) {
      if (x < next || y < 24) continue; const i = o.length;
      o.push({ x, y: y + 1, len: 2 + (i * 29) % 6, wait: (i * 17) % 30, w: i % 4 ? 1 : 2 }); next = x + 7 + (i * 5) % 9;
    }
    return o;
  }

  /** A band across the picture, high above the knight who has won, or at the foot of the picture below the one who lies there. All letters stand after .9 s */
  private banner(s: HudState): void {
    const { c, W, H } = this, won = s.won, t = wordT(s) + 0.2, k = frame(t); if (t < 0) return;
    // the band closes again, only the way back into the fight stays
    const shut = won && s.flow === 'retry_prompt' ? Math.max(0, frame(s.flowT - 3)) : 0, prompt = () => { if (s.flow === 'retry_prompt' && (shut || frame(s.flowT) % 20 < 14)) iconLine(c, HINT.retry[s.device], ink(ARCADE, TEXT.retry.toUpperCase(), won ? GOLD : HOT), W, H - 14); };
    if (shut >= 4) { prompt(); return; }
    const L = this.spelled()[won ? 'win' : 'lose'], open = Math.min(1, k / 4, 1 - shut / 4), half = Math.round(20 * open), cy = won ? Math.round(H * 0.235) : H - 41,
      top = cy - half, x0 = Math.round((W - L.w) / 2), y0 = cy - 18, light = won ? PAL.y : '#c81830', dark = won ? PAL.g : '#5c0824';
    this.fill(won ? '#1c0c38' : '#18030e', 0, top, W, half * 2);
    if (open === 1) { veil(c, 0, top - 10, W, 10, 0, 0.7); if (won) veil(c, 0, cy + half, W, 10, 0.7, 0); else veil(c, 0, cy + half, W, H - cy - half, 0.86); }
    this.fill(light, 0, top, W, 1); this.fill(dark, 0, top + 1, W, 1); this.fill(dark, 0, cy + half - 2, W, 1); this.fill(light, 0, cy + half - 1, W, 1);
    c.save(); c.beginPath(); c.rect(0, top + 2, W, half * 2 - 4); c.clip();
    L.list.forEach((l, i) => {
      const q = k - 3 - (i * 0.7 | 0); if (q < 0) return;
      const y = keys(won ? [-34, -20, -8, 3, -2, 0] : [-40, -24, -8, 0, -2, 0], q), shake = !won && q > 3 && q < 8 ? (q % 2 ? 1 : -1) : 0; c.drawImage(l.cv, x0 + l.x + shake, y0 + y);
    });
    // sparks sit on the upper edge of the letters: one that stands free beside them would read as a full stop
    if (won && k > 22) {
      if (!this.crest.length) this.crest = this.edge(L, 1);
      for (let i = 0; i < 9; i++) {
        const ph = frame(t, 12) + i * 5, a = ph % 14; if (a > 5) continue;
        const st = this.stars[keys([0, 1, 2, 2, 1, 0], a)], p = this.crest[(Math.floor(ph / 14) * 7 + i * 31) * 37 % this.crest.length];
        c.drawImage(st, x0 + p.x - (st.width >> 1), y0 + p.y - (st.height >> 1));
      }
    }
    if (!won && k > 26) {
      if (!this.drips.length) this.drips = this.feet(L);
      for (const d of this.drips) {
        const n = Math.min(d.len, Math.floor((k - 26 - d.wait) / 4));
        if (n > 0) { this.fill('#b81434', x0 + d.x, y0 + d.y, d.w, n); this.fill('#ff5848', x0 + d.x, y0 + d.y + n - 1, d.w, 1); }
      }
    }
    c.restore();
    prompt();
  }

  /* ------------------------------------------------------------------ pause */

  /** two windows: what can be chosen, and the controls of the device in his hands, as many words as there is room for */
  private pause(s: HudState): void {
    const { c, W, H } = this, m = s.menu, dev = s.device === 'mouse' ? 'kbm' : 'pad', wide = W >= 424, mw = wide ? 220 : 190, on = frame(s.pausedT, 3) % 2,
      fit = (['words', 'signs', 'least'] as const).find(f => mw + controls(dev, f).width + 18 <= W), list = fit ? controls(dev, fit, H < 205) : null, h = list?.height ?? 140, row = Math.floor((h - 44) / ITEMS.length),
      gap = list ? Math.min(14, Math.floor((W - mw - list.width) / 3)) : 0, x = Math.round((W - mw - gap - (list?.width ?? 0)) / 2), top = Math.max(26, Math.round((H - h) / 2) + 3);
    veil(c, 0, 0, W, H, keys([0.3, 0.5, 0.74], frame(s.pausedT, 30))); this.centre(ink(ARCADE, TEXT.paused.toUpperCase(), GOLD2), Math.round((top - 20) / 2));
    panel(c, x, top, mw, h); if (list) c.drawImage(list, x + mw + gap, top);
    ITEMS.forEach((id, i) => {
      const y = top + 8 + i * row, mine = id === m.item, look = !m.usable(id) ? DIM : mine ? GOLD : WHITE, right = x + mw - 9, words = m.options(id), w = 8 * Math.max(0, ...words.map(o => o.length)), a = right - w - 24,
        full = TEXT.menu[id].short.toUpperCase(), name = words.length && x + 24 + measure(ARCADE, full) > a ? full.replace(/^\S+ /, '') : full;   // "look up/down" gives way to its value
      if (mine) { this.fill('#4a3aa0', x + 5, y - 3, mw - 10, 14); this.fill('#7a68d8', x + 5, y - 3, mw - 10, 1); c.drawImage(this.pointer, x + 8 + on, y - 1); }
      c.drawImage(ink(ARCADE, name, look), x + 20, y); this.put(id, x + 4, y - 4, mw - 8, row);
      if (id === 'volume' || id === 'mouse') this.meter(id, m.share(id), wide ? m.number(id) : '', right, y, look);
      else if (words.length) {
        const n = m.chosen(id), t = ink(ARCADE, words[n].toUpperCase(), look);
        c.drawImage(t, a + 12 + ((w - t.width) >> 1), y); if (n > 0) c.drawImage(ink(ARCADE, '<', look), a + 1, y); if (n < words.length - 1) c.drawImage(ink(ARCADE, '>', look), right - 8, y);
        this.put(`${id}.-1`, a - 4, y - 4, 15, row); this.put(`${id}.1`, right - 11, y - 4, 15, row);
      }
    });
    this.fill(PAL.g, x + 8, top + h - 36, mw - 16, 1); wrapped(s.note, mw - 20).forEach((l, i) => c.drawImage(ink(SMALL, l, PLAIN), x + 10, top + h - 31 + i * SMALL.h));
    const line = LEGEND.map(l => [l[s.device], l.text]), wide2 = line.map(l => binding(null, l, 0, 0)), all = wide2.reduce((a, b) => a + b + 11, -11); let lx = Math.round((W - all) / 2);
    line.forEach((l, i) => { binding(c, l, lx, Math.min(H - 13, top + h + 7), TINY); lx += wide2[i] + 11; });
  }

  /** twenty cells. The volume runs from green to red like the level meter of an old deck, the speed of the mouse is cold light */
  private meter(id: Item, share: number, number: string, right: number, y: number, look: Ink): void {
    const w = CELLS * 3 + 1, x = right - w - (number ? 30 : 0); this.fill(K, x - 2, y - 1, w + 4, 10); this.fill(PAL.G, x - 1, y, w + 2, 8); this.fill(K, x, y + 1, w, 6);
    for (let i = 0; i < CELLS; i++) {
      const on = i < Math.round(share * CELLS), X = x + 1 + i * 3, [face, top] = id === 'mouse' ? ['#3098e8', '#a0f0ff'] : i < 12 ? ['#50d850', '#b8ffa0'] : i < 16 ? ['#ffd048', '#fff0b0'] : ['#ff5038', '#ffb8a0'];
      this.fill(on ? face : '#2c1838', X, y + 2, 2, 4); if (on) this.fill(top, X, y + 2, 2, 1);
    }
    if (number) { const n = ink(ARCADE, number, look); this.c.drawImage(n, right - n.width, y); } this.put(`${id}.slide`, x, y - 4, w, 16);
  }

  /* ------------------------------------------------------------------- swap */

  /** an old tube is switched on: a bright line in the dark, two frames later it opens to the whole picture */
  private tube(n: number): void {
    const { c, W, H } = this, mid = H >> 1, half = Math.round(mid * keys([0, 0, 0.12, 0.42, 0.8, 1], n)); this.fill('#000', 0, 0, W, mid - half); this.fill('#000', 0, mid + half, W, H - mid - half);
    if (n < 2) {
      const w = n ? W : Math.round(W * 0.36), x = (W - w) >> 1; this.fill('#2060b0', x, mid - 3, w, 7); this.fill('#58d0ff', x + 2, mid - 2, w - 4, 5); this.fill('#ffffff', x + 6, mid - 1, w - 12, 3); return;
    }
    c.globalAlpha = keys([0, 0, 0.7, 0.4, 0.2, 0.08], n); this.fill('#d8f8ff', 0, mid - half, W, half * 2); c.globalAlpha = 1; this.fill('#ffffff', 0, mid - half, W, 1); this.fill('#ffffff', 0, mid + half - 1, W, 1);
  }

  /** The name of the look, small and in the corner: the next blow may be on its way. A look that is not ready yet is announced in the same place */
  private caption(s: HudState): void {
    const k = frame(s.swapT), name = s.wish ? `${TEXT.style[s.wish]} ${TEXT.wait.replace(/\W+$/, '')}${'.'.repeat(frame(s.wishT, 3) % 4)}` : TEXT.style.retro; if (!s.wish && k > 24 && k % 2) return;
    this.c.drawImage(ink(ARCADE, name.toUpperCase(), GOLD), 7 - (s.wish ? 0 : keys([60, 24, 8, 0], k - 4)), 7);
  }
}
