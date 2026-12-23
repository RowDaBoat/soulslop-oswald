/** The souls look of the hud: DOM and inline svg above the canvas. update() is a pure function of HudState. */
import { CFG } from '../../core/config';
import { ENDING } from '../../core/config.ending';
import { Box, h, lerp, markup, move, outCubic, outQuint, scale, seg, smooth, window4 } from '../anim';
import { CONTROLS, HINT, LEGEND, LESSONS, TEXT } from '../controls';
import { ITEMS, type Item } from '../menu';
import type { HudState } from '../state';
import type { HudTheme } from '../theme';
import { SoulsBar } from './bar';
import { Flask } from './flask';
import { bindingHtml, partHtml } from './glyphs';
import { BOSS_CAP, DEFS, KNOB, RETICLE, SEAL, SWORD, rule } from './ornaments';
import './souls.css';

/** letters that can drift apart. Positions are measured once per layout, so kerning survives. */
class Lettering {
  readonly el: HTMLElement; private letters: HTMLElement[] = []; private last = NaN;
  constructor(cls: string, private readonly text: string) {
    this.el = h(`div.${cls}`, { 'aria-label': text });
    for (const c of text) { const s = h('span', { 'aria-hidden': 'true' }, c === ' ' ? '\u00a0' : c); this.letters.push(s); this.el.append(s); }
  }
  layout(): void {
    const probe = h('div.probe'); probe.textContent = this.text; this.el.append(probe);
    const node = probe.firstChild as Text, r = document.createRange(), o = probe.getBoundingClientRect(); const xs: number[] = [];
    for (let i = 0; i < this.text.length; i++) { r.setStart(node, i); r.setEnd(node, i + 1); xs.push(r.getBoundingClientRect().left - o.left); }
    probe.remove(); this.letters.forEach((s, i) => { s.style.left = (xs[i] - o.width / 2).toFixed(2) + 'px'; }); this.last = NaN;
  }
  /** k in em: how far each letter has moved from its place, per step from the middle */
  spread(px: number): void {
    if (Math.abs(px - this.last) < 0.004) return; this.last = px; const mid = (this.letters.length - 1) / 2;
    this.letters.forEach((s, i) => { s.style.transform = `translate3d(${((i - mid) * px).toFixed(3)}px,0,0)`; });
  }
}

/** length of a slider in --u, as in souls.css */
const SLIDE = 24;

/** one entry of the pause panel. A slider has a knob, a fill and a number, a choice has its words */
interface Row { el: HTMLElement; knob?: Box; fill?: Box; number?: Box; words: HTMLElement[]; shown: string }

export class SoulsTheme implements HudTheme {
  readonly el = h('div.souls'); readonly panel: HTMLElement; readonly ready: Promise<unknown>;
  private u = 10; private hlth = new SoulsBar('hp', 'right'); private stam = new SoulsBar('st', 'right'); private boss = new SoulsBar('boss', 'left');
  private player: Box; private seal: Box; private sealGlow: Box; private stamWrap: Box; private stamFlash: Box; private hpGlow: Box;
  private bossBox: Box; private bossName: Box; private bossDmg: Box; private bossBar: Box; private bossLine: Box; private capL: Box;
  private capR: Box; private bossShade: Box; private spark: Box; private gems: Box[];
  private potion: Box; private flask = new Flask(); private count: Box; private potionKey: HTMLElement; private countWrap: Box;
  private hint: Box; private hintText: Box; private hintGlyph: HTMLElement; private reticle: Box; private taught = '';
  private title: Box; private titleName: Box; private titleSub: Box; private press: Box; private lists: Box[] = []; private scrim: Box;
  private credits: Box;
  private banner: Box; private band: Box;
  private words = { win: new Lettering('word.win', TEXT.victory), lose: new Lettering('word.lose', TEXT.defeat) };
  private auras = { win: new Lettering('word.aura.win', TEXT.victory), lose: new Lettering('word.aura.lose', TEXT.defeat) };
  private wordBox: Record<'win' | 'lose', Box>; private auraBox: Record<'win' | 'lose', Box>;
  private rules: Box[] = []; private prompt: Box; private promptGlyph: HTMLElement;
  private pause: Box; private rows: Record<Item, Row>; private note: Box; private legend: HTMLElement[];
  private caption: Box; private look: Box; private flash: Box; private wipe: Box; private place: Box; private letterbox: [Box, Box]; private black: Box;
  private skip: Box; private skipGlyph: HTMLElement;
  private dev = ''; private shownDmg = -1; private ended = false;

  constructor() {
    const box = (sel: string, ...k: (Node | string)[]) => new Box(h(sel, null, ...k));
    const svg = (vb: string, body: string, cls: string) => markup(`<svg class="${cls}" viewBox="${vb}" aria-hidden="true">${body}</svg>`);
    const line = (z: number, cls = 'r') => h('div.' + cls, null, markup(rule(z)));
    this.el.append(markup(DEFS)); this.ready = this.flask.ready;

    // player: health and stamina hang from a seal in the upper right corner
    this.seal = box('div.seal', svg('-30 -30 60 60', SEAL + `<g transform="translate(0 .6) scale(.9)">${SWORD}</g>`, 'seal-svg'));
    this.sealGlow = box('div.seal-glow');
    this.hpGlow = box('div.hp-glow'); this.stamFlash = box('div.st-flash'); this.hlth.el.append(this.hpGlow.el); this.stam.el.append(this.stamFlash.el);
    this.stamWrap = new Box(this.stam.el);
    this.player = box('div.player', this.sealGlow.el, this.hlth.el, this.stam.el, this.seal.el);

    // boss
    const cap = () => svg('-30 -26 110 52', BOSS_CAP, 'cap'); this.gems = [box('div.gem'), box('div.gem')];
    this.capL = box('div.capbox.l', cap(), this.gems[0].el); this.capR = box('div.capbox.r', cap(), this.gems[1].el);
    this.bossName = box('div.name', CFG.boss.name); this.bossDmg = box('div.dmg'); this.bossLine = box('div.line'); this.spark = box('div.spark');
    this.bossShade = box('div.shade'); this.bossBar = new Box(this.boss.el);
    this.bossBox = box('div.bossbox', this.bossShade.el, this.bossName.el, this.bossDmg.el, this.boss.el, this.bossLine.el, this.spark.el,
      this.capL.el, this.capR.el);

    // potions
    this.count = box('span.n', '5'); this.countWrap = box('div.count', h('span.x', null, 'x'), this.count.el); this.potionKey = h('div.hintkey');
    this.potion = box('div.potion', h('div.pshade'), this.flask.el, this.countWrap.el, this.potionKey);

    // hints of the first battles
    this.hintGlyph = h('span.g'); this.hintText = box('span.t'); this.reticle = new Box(svg('-12 -12 24 24', RETICLE, 'reticle'));
    this.hint = box('div.hint', this.hintGlyph, h('span.w', null, this.reticle.el, this.hintText.el));

    // title
    this.scrim = box('div.scrim'); this.titleName = new Box(h('div.tname', { role: 'img', 'aria-label': TEXT.title }));
    this.titleSub = box('div.tsub', line(0.9), h('span', null, TEXT.subtitle), line(0.9));
    this.press = box('div.press', TEXT.press); this.credits = box('div.credits', TEXT.credits.join(' '));
    const list = (dev: 'kbm' | 'pad') => h(`div.list.${dev}`, null, h('h3', null, TEXT[dev]), line(1.1),
      ...CONTROLS.map(c => h('div.row', null, h('span.act', null, c.action), h('i'), markup(`<span class="bind">${bindingHtml(c[dev])}</span>`))));
    this.lists = [new Box(list('kbm')), new Box(list('pad'))];
    this.title = box('div.title', this.titleName.el, this.titleSub.el, ...this.lists.map(l => l.el), h('div.foot', null, this.press.el, this.credits.el));

    // end of the fight
    this.band = box('div.band');
    this.rules = [new Box(line(1.4, 'r.top')), new Box(line(1.4, 'r.bot'))];
    this.wordBox = { win: new Box(this.words.win.el), lose: new Box(this.words.lose.el) };
    this.auraBox = { win: new Box(this.auras.win.el), lose: new Box(this.auras.lose.el) };
    this.banner = box('div.banner', this.band.el, ...this.rules.map(r => r.el), this.auras.win.el, this.auras.lose.el, this.words.win.el, this.words.lose.el);
    this.promptGlyph = h('span.g'); this.prompt = box('div.prompt', this.promptGlyph, h('span', null, TEXT.retry));

    // pause
    const m = TEXT.menu, words = { invert: TEXT.tilt, quality: TEXT.quality } as Partial<Record<Item, readonly string[]>>;
    this.rows = Object.fromEntries(ITEMS.map(id => {
      const r: Row = { el: h('div.item', { 'data-item': id }, h('span.lab', null, m[id].name)), words: [], shown: '' };
      if (id === 'volume' || id === 'mouse') {
        r.knob = new Box(svg('-12 -12 24 24', KNOB, 'knob')); r.fill = box('div.sfill'); r.number = box('span.val');
        r.el.append(h('span.slider', { 'data-slide': '' }, h('div.strack'), r.fill.el, r.knob.el), r.number.el);
      }
      r.words = (words[id] ?? []).map((w, n) => h('b', { 'data-pick': String(n) }, w)); if (r.words.length) r.el.append(h('span.words', null, ...r.words));
      return [id, r];
    })) as unknown as Record<Item, Row>;
    this.note = box('p.note'); this.legend = LEGEND.map(l => h('span', null, h('span.g'), h('span', null, l.text)));
    this.panel = h('div.pause', { 'data-ui': 'pause', tabindex: '-1', role: 'dialog', 'aria-label': TEXT.paused },
      h('div.pin', null, h('h2', null, TEXT.paused), line(1.5),
        h('div.cols', null, h('div.menu', null, ...ITEMS.map(id => this.rows[id].el), this.note.el), h('div.keys', null, list('kbm'), list('pad'))),
        h('div.legend', null, ...this.legend)));
    this.pause = new Box(this.panel);

    // over everything
    this.place = box('div.place', h('span', null, TEXT.place), line(1.2));
    this.letterbox = [box('div.lbx.t'), box('div.lbx.b')]; this.skipGlyph = h('span.g');
    this.skip = box('div.skip', this.skipGlyph, h('span', null, TEXT.skip)); this.look = box('span'); this.caption = box('div.caption', this.look.el, line(0.8));
    this.flash = box('div.flash'); this.wipe = box('div.wipe'); this.black = box('div.black');
    this.el.append(this.letterbox[0].el, this.letterbox[1].el, this.place.el, this.skip.el, this.player.el, this.bossBox.el, this.potion.el,
      this.hint.el, this.banner.el, this.prompt.el, this.scrim.el, this.title.el, this.black.el, this.pause.el, this.flash.el,
      this.wipe.el, this.caption.el);
    for (const b of [this.title, this.scrim, this.banner, this.prompt, this.pause, this.flash, this.wipe, this.caption, this.place, this.black,
      this.player, this.bossBox, this.potion, this.hint, this.skip, ...this.letterbox]) b.opacity(0);
  }

  layout(W: number, H: number, dpr: number): void {
    const u = this.u = Math.min(H, W / 1.5) / 100, sn = (v: number) => Math.round(v * dpr) / dpr, st = this.el.style; const hl = Math.max(1 / dpr, sn(u * 0.1));
    st.setProperty('--u', u.toFixed(4) + 'px'); st.setProperty('--hl', hl + 'px'); st.setProperty('--m', sn(u * 4.8) + 'px');
    this.hlth.layout(sn(u * 38), sn(u * 1.2), dpr, 'right'); this.stam.layout(sn(u * 28), sn(u * 0.85), dpr, 'right');
    const bw = sn(Math.min(u * 112, W * 0.62)), bh = sn(u * 1.5); this.boss.layout(bw, bh, dpr, 'both'); this.bossBox.el.style.width = bw + 'px';
    this.bossBox.el.style.left = sn((W - bw) / 2) + 'px'; this.bossBox.el.style.height = bh + 'px';
    const gap = Math.max(1 / dpr, sn(bh * 0.17)), k = (bh + gap * 2) / 18; st.setProperty('--ck', k.toFixed(4)); st.setProperty('--cg', gap + 'px');
    this.flask.layout(u, dpr); for (const l of [this.words.win, this.words.lose, this.auras.win, this.auras.lose]) l.layout(); this.dev = '';
    this.shownDmg = -1;
  }

  update(s: HudState): void {
    const u = this.u, f = s.flow, end = f === 'victory' || f === 'defeat' || f === 'retry_prompt', fight = f === 'fight';
    if (this.dev !== s.device) this.device(s);

    /* ---- letterbox, name of the place */
    const lb = f === 'intro' ? outCubic(seg(s.flowT, 0, 0.9)) : fight ? 1 - outCubic(seg(s.flowT, 0, 1)) : 0;
    this.letterbox[0].opacity(lb > 0 ? 1 : 0); this.letterbox[1].opacity(lb > 0 ? 1 : 0);
    if (lb > 0) {
      const y = ((1 - lb) * 100).toFixed(1); this.letterbox[0].transform(`translate3d(0,-${y}%,0)`); this.letterbox[1].transform(`translate3d(0,${y}%,0)`);
    }
    // over the dark vault of the wide shot, in the first entrance only: before it are the points of the gate and bright fog
    // the words of the panel stand where other words of the middle may stand
    const pz = s.paused ? smooth(seg(s.pausedT, 0, 0.22)) : 1 - smooth(seg(s.pausedT, 0, 0.18)), free = 1 - pz;
    this.place.opacity(f === 'intro' && s.prev === 'title' ? free * window4(s.flowT, 3.05, 3.6, 4.6, 5.1) : 0);
    this.skip.opacity(f === 'intro' ? window4(s.askT, 0, 0.12, s.askFor - 0.3, s.askFor) : 0);

    /* ---- player */
    const hud = fight ? outCubic(seg(s.fightT, 0.05, 0.8)) : end ? 1 - smooth(seg(s.endT, 0.6, 1.8)) : 0;
    this.player.opacity(hud); this.potion.opacity(hud);
    if (hud > 0) {
      this.hlth.set(s.hp.value, s.hp.ghost); this.stam.set(s.stamina.value, s.stamina.ghost);
      const low = fight && s.hp.value < 0.3 && s.hp.value > 0,
        pulse = low ? Math.round((0.5 + 0.5 * Math.sin(s.time * (s.hp.value < 0.15 ? 8.2 : 5.4))) * 40) / 40 : 0;
      const hit = 1 - seg(s.hurtT, 0, 0.5); this.hpGlow.opacity(Math.max(low ? 0.25 + 0.75 * pulse : 0, hit * hit));
      this.sealGlow.opacity(low ? 0.2 + 0.6 * pulse : 0);
      const jolt = s.hurtT < 0.4 ? (1 - s.hurtT / 0.4) ** 2 * Math.min(1, s.hurt * 5 + 0.4) : 0;
      this.player.transform(jolt > 0.01 ? move(Math.sin(s.hurtT * 95) * jolt * u * 0.5, Math.cos(s.hurtT * 80) * jolt * u * 0.35) : '');
      const ex = Math.min(s.exhaustedT, s.brokenT), sh = ex < 0.5 ? (1 - ex / 0.5) ** 1.5 : 0;
      this.stamWrap.transform(sh > 0.01 ? move(Math.sin(ex * 62) * sh * u * 0.75) : '');
      this.stamFlash.opacity(ex < 0.7 ? (1 - seg(ex, 0.12, 0.7)) * (Math.floor(ex / 0.09) % 2 ? 0.45 : 1) : 0);
      // potions
      this.flask.update(s, u); this.count.text(String(s.potions));
      const pop = Math.min(s.healT, s.emptyT) / 0.45, none = s.emptyT < s.healT;
      this.countWrap.transform(pop >= 1 ? '' : none ? move(Math.sin(pop * 26) * (1 - pop) * u * 0.6) : scale(1 + 0.28 * (1 - outCubic(pop))));
      this.countWrap.opacity(s.potions ? 1 : 0.5);
    }

    /* ---- boss */
    const gone = end ? 1 - smooth(seg(s.endT, s.won ? 1.1 : 0.7, s.won ? 2.3 : 1.7)) : fight ? 1 : 0; this.bossBox.opacity(gone);
    if (gone > 0) {
      const t = fight ? s.fightT : 99, line = outQuint(seg(t, 0.15, 1.15)), caps = outCubic(seg(t, 0.75, 1.5)), body = smooth(seg(t, 0.7, 1.3)),
        rise = smooth(seg(t, 1.0, 2.35));
      this.bossLine.opacity(line * (1 - 0.999 * smooth(seg(t, 1.2, 1.9)))); this.bossLine.transform(`scaleX(${Math.max(0.001, line).toFixed(4)})`);
      this.spark.opacity(window4(t, 0.12, 0.3, 0.5, 1.5)); this.spark.transform(scale(lerp(0.4, 1.5, outCubic(seg(t, 0.12, 1.5)))));
      this.capL.opacity(caps); this.capR.opacity(caps); const cx = (1 - caps) * u * 5;
      this.capL.transform(move(cx) + ' scaleX(-1)'); this.capR.transform(move(-cx));
      const rage = s.rage ? Math.max(1 - seg(s.rageT, 0, 1.4), Math.round((0.5 + 0.22 * Math.sin(s.time * 3.1)) * 40) / 40) * (end ? 0 : 1) : 0;
      for (const g of this.gems) g.opacity(rage);
      this.bossBar.opacity(body); this.bossShade.opacity(body); this.boss.set(s.boss.value * rise, s.boss.ghost * rise);
      const nm = smooth(seg(t, 0.85, 1.9)); this.bossName.opacity(nm);
      this.bossName.transform(nm < 1 ? move((1 - outCubic(seg(t, 0.85, 2.3))) * u * -1.6) : '');
      const d = s.dealt > 0 ? 1 - smooth(seg(s.bossHitT, 2.1, 2.7)) : 0; this.bossDmg.opacity(d);
      if (d > 0 && this.shownDmg !== s.dealt) { this.shownDmg = s.dealt; this.bossDmg.text(String(Math.round(s.dealt))); }
      const j = s.bossHitT < 0.22 ? (1 - s.bossHitT / 0.22) ** 2 : 0; this.bossDmg.transform(j > 0.01 ? move(0, -j * u * 0.5) : '');
    }

    /* ---- what nobody guesses, one line at a time. The first tap of the lock is answered */
    const les = LESSONS[s.lesson], done = s.lessonOut < 9, won = done && les?.id === 'lock' && s.locked,
      hi = les && fight ? Math.min(smooth(seg(s.lessonT, 0, 0.4)), done ? 1 - smooth(seg(s.lessonOut, won ? 1.1 : 0.1, won ? 1.7 : 0.6)) : 1) : 0; this.hint.opacity(hi);
    if (les && hi > 0) {
      const id = les.id + s.device + won;
      if (id !== this.taught) {
        this.taught = id; this.hintText.text(won ? TEXT.locked : les.text); this.hintGlyph.innerHTML = won ? '' : bindingHtml(les[s.device]);
        this.hintGlyph.style.display = won ? 'none' : ''; this.reticle.el.style.display = won ? '' : 'none';
      }
      const k = 1 - outCubic(Math.min(1, s.lockT / 0.5)); if (won) this.reticle.transform(k > 0 ? `${scale(1 + 0.9 * k)} rotate(${(90 * k).toFixed(1)}deg)` : '');
    }

    /* ---- title */
    const tt = f === 'title' ? s.flowT : 99, out = f === 'title' ? 1 : s.prev === 'title' ? 1 - smooth(seg(s.flowT, 0, 0.7)) : 0;
    this.title.opacity(out); this.scrim.opacity(out * (f === 'title' ? smooth(seg(tt, 0, 0.8)) : 1));
    if (out > 0) {
      this.titleName.opacity(smooth(seg(tt, 0.3, 1.9)));
      this.titleName.transform(tt < 4 ? scale(lerp(1.045, 1, outCubic(seg(tt, 0.3, 3.6)))) : '');
      this.titleSub.opacity(smooth(seg(tt, 1.1, 2.2)));
      for (const l of this.lists) l.opacity(smooth(seg(tt, 1.0, 1.9)) * 0.96);
      this.credits.opacity(smooth(seg(tt, 1.9, 2.9)) * 0.95);
      this.press.opacity(smooth(seg(tt, 1.9, 2.7)) * (0.76 + 0.24 * Math.cos((tt - 2.7) * 2.1)));
    }

    /* ---- end of the fight: first the fall, then the words, whole after .9 s */
    this.banner.opacity(end ? free * (1 - s.calm) : 0); if (end !== this.ended) { this.ended = end; this.banner.el.classList.toggle('won', s.won); }
    if (end) {
      const me = s.won ? 'win' : 'lose', ot = s.won ? 'lose' : 'win', e = s.endT - ENDING[s.won ? 'victory' : 'defeat'].words, on = smooth(seg(e, 0, 0.9));
      this.band.opacity(smooth(seg(e, -0.3, 0.7))); this.wordBox[ot].opacity(0); this.auraBox[ot].opacity(0);
      const drift = lerp(-0.1, 0.42, outCubic(seg(e, 0, 7))); this.wordBox[me].opacity(on); this.words[me].spread(u * drift);
      // the glow flares up, runs a little ahead of the letters and settles into a faint halo
      const flare = window4(e, 0.1, 0.9, 1.2, 3.9); this.auraBox[me].opacity(on * lerp(s.won ? 0.34 : 0.22, s.won ? 1 : 0.8, flare));
      this.auras[me].spread(u * (drift + 0.16 * outCubic(seg(e, 0.1, 3.9)) * flare));
      for (const r of this.rules) { r.opacity(s.won ? smooth(seg(e, 0.3, 1.3)) : 0); r.prop('--s', lerp(0.4, 1, outCubic(seg(e, 0.2, 2.2))).toFixed(3)); }
    }
    const pr = f === 'retry_prompt' ? smooth(seg(s.flowT, 0.1, 1)) : 0; this.prompt.opacity(pr * free * (0.82 + 0.18 * (1 - s.calm) * Math.cos(Math.max(0, s.flowT - 1) * 2.3)));

    /* ---- pause */
    this.pause.opacity(pz); this.panel.style.pointerEvents = s.paused ? 'auto' : 'none';
    if (pz > 0) this.menu(s);

    /* ---- swap of the style: a dark frame, a gold flash, then the name of the look */
    const w = s.swapT; this.wipe.opacity(w < 0.05 ? 1 : 0); this.flash.opacity(w >= 0.05 && w < 0.5 ? (1 - seg(w, 0.05, 0.5)) ** 2 * 0.55 : 0);
    // small and in the corner, so that the next blow can be read. A look that is not ready yet is announced in the same place
    this.caption.opacity(s.wish ? smooth(seg(s.wishT, 0, 0.3)) : window4(w, 0.12, 0.4, 1.1, 1.6)); this.look.text(s.wish ? `${TEXT.style[s.wish]}, ${TEXT.wait}` : TEXT.style.souls);
    this.black.opacity(s.openT < 1.2 ? 1 - smooth(seg(s.openT, 0.12, 1.1)) : 0);
  }

  private menu(s: HudState): void {
    const m = s.menu, u = this.u; this.note.text(s.note);
    for (const id of ITEMS) {
      const r = this.rows[id], ok = m.usable(id), state = `${id === m.item}${ok}${m.chosen(id)}`;
      if (state !== r.shown) {
        r.shown = state; r.el.classList.toggle('on', id === m.item); r.el.classList.toggle('off', !ok); const c = m.chosen(id); r.words.forEach((w, n) => w.classList.toggle('on', n === c));
      }
      if (r.knob) { const k = m.share(id); r.knob.transform(move(k * u * SLIDE)); r.fill!.transform(`scaleX(${k.toFixed(3)})`); r.number!.text(m.number(id)); }
    }
  }

  private device(s: HudState): void {
    this.dev = s.device; this.taught = ''; this.potionKey.innerHTML = partHtml(HINT.potion[s.device]); this.promptGlyph.innerHTML = partHtml(HINT.retry[s.device]); this.skipGlyph.innerHTML = partHtml(HINT.any[s.device]);
    LEGEND.forEach((l, i) => { this.legend[i].firstElementChild!.innerHTML = partHtml(l[s.device]); }); this.el.dataset.device = s.device;
  }
}
