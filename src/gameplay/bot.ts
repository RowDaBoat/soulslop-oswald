/**
 * Players made of rules, for balancing and for watching the game run. They press the same buttons as a human and see what a human sees, late
 * and with a trembling hand: `reaction` delays what they notice, `jitter` spreads their timing, `lapse` makes them sleep through a blow.
 * Most of them read Oswald and answer him. Those with a `trick` have a single idea, as many people play when nobody stops them: the balance has to hold against them as well.
 */
import { CFG } from '../core/config';
import { Random, angleTo, clamp, yawOf } from '../core/math';
import type { Game } from './context';
import { ATTACKS, type AttackName } from './boss';
import { eventTime, travel } from './clips';

export interface BotSkill {
  /** seconds until it notices that Oswald does something new */
  reaction: number;
  /** standard deviation of its timing in seconds */
  jitter: number;
  /** how often it dares a parry instead of blocking */
  parry: number;
  /** how often it does not defend at all */
  lapse: number;
  /** swings it takes in one opening */
  greed: number;
  /** health (0..1) below which it wants to drink */
  drinkAt: number;
  /** how often it walks out of reach instead of taking the blow on the shield */
  space: number;
  /** mash: goes up to him and strikes without end, drinks at his feet. shield: hides behind it until he is done, then strikes. circle: always walks to its own right and in */
  trick?: 'mash' | 'shield' | 'circle';
  /** mash: how fast it walks round him meanwhile (1 = to its right, -1 = to its left), and how many of the swings are heavy (0..1) */
  round?: number; heavy?: number;
}
const MASHER: BotSkill = { reaction: 0, jitter: 0, parry: 0, lapse: 1, greed: Infinity, drinkAt: .4, space: 0, trick: 'mash' };
export const SKILLS = {
  /** stands still */
  dummy: { reaction: 9, jitter: 0, parry: 0, lapse: 1, greed: 0, drinkAt: 0, space: 0 },
  /** strikes when he is open, never defends */
  brawler: { reaction: .3, jitter: .1, parry: 0, lapse: 1, greed: 9, drinkAt: .4, space: 0 },
  novice: { reaction: .42, jitter: .16, parry: .15, lapse: .4, greed: 3, drinkAt: .35, space: .2 },
  average: { reaction: .35, jitter: .11, parry: .2, lapse: .24, greed: 2, drinkAt: .45, space: .35 },
  good: { reaction: .24, jitter: .05, parry: .4, lapse: .07, greed: 3, drinkAt: .5, space: .5 },
  expert: { reaction: .19, jitter: .028, parry: .85, lapse: .015, greed: 4, drinkAt: .5, space: .3 },
  masher: MASHER, masher_right: { ...MASHER, round: 1 }, masher_left: { ...MASHER, round: -1 }, masher_heavy: { ...MASHER, round: 1, heavy: 1 }, masher_mixed: { ...MASHER, round: -1, heavy: .5 },
  shield: { reaction: .32, jitter: 0, parry: 0, lapse: .1, greed: 2, drinkAt: .45, space: 0, trick: 'shield' },
  circler: { reaction: .3, jitter: 0, parry: 0, lapse: 0, greed: 4, drinkAt: .5, space: 0, trick: 'circle' },
} satisfies Record<string, BotSkill>;

type Plan = { how: 'parry' | 'block' | 'none' | 'space'; error: number; done: boolean };
type Hands = { move: [number, number]; look?: [number, number]; block: boolean };

export function createBot(g: Game, k: BotSkill, seed = 1): (dt: number) => void {
  const { w, player: P, boss: B, input, cam } = g, C = CFG.player, rnd = new Random(seed * 7919 + 13), gauss = () => (rnd.next() + rnd.next() + rnd.next() + rnd.next() - 2) * 1.73;
  let t = 0, attackSeen = 0, attackKey = '', side = 1, sideTime = 0, swings = 0, nextPress = 0, drinkTry = 0, wave: Plan['how'] = 'block', asleep = false;
  const plans = new Map<string | number, Plan>(), circlets = new Map<string | number, Plan>();
  /** the attack it believes he is in, the how manyth that is */
  let seen: AttackName | null = null, count = -1;

  // what it has learned about the two: how far its light swings reach from a standing start, when the last blow of each of his attacks is over, how long the potion takes
  const reachMe = Math.min(...['light_1', 'light_2'].map(c => { const s = P.shapes[c]?.strikes[0]; return s ? Math.max(s.reach, 1.3) + Math.max(0, travel(P.shapes[c], 0, s.contact)) + .3 : 1.9; })) + C.lunge.far;
  const over = Object.fromEntries(ATTACKS.map(a => [a, Math.max(...B.character.animator.meta(a).events.filter(e => e.n === 'hit_off' || e.n === 'shoot').map(e => e.t))])) as Record<AttackName, number>;
  const first = Object.fromEntries(ATTACKS.map(a => [a, B.shapes[a].strikes[0]?.contact ?? eventTime(B.character.animator.meta(a), 'shoot', .3) + .4])) as Record<AttackName, number>;
  const parry = P.character.animator.meta('parry'), mid = (eventTime(parry, 'parry_on', .12) + eventTime(parry, 'parry_off', .4)) / 2, sip = eventTime(P.character.animator.meta('drink'), 'drink', .5) / C.drinkPace;

  const plan = (map: Map<string | number, Plan>, key: string | number, canSpace: boolean): Plan => {
    let p = map.get(key);
    if (!p) {
      const r = rnd.next(); let how: Plan['how'] = r < k.lapse ? 'none' : rnd.next() < k.parry ? 'parry' : canSpace && rnd.next() < k.space ? 'space' : 'block';
      if (P.stamina < 8 && how !== 'none') how = canSpace ? 'space' : 'none';
      p = { how, error: gauss() * k.jitter, done: false }; map.set(key, p); if (map.size > 60) map.delete(map.keys().next().value!);
    }
    return p;
  };
  /** one of the swings it allows itself, pressed when it takes effect at once */
  const strike = (kind: 'light' | 'heavy') => { if (t > nextPress && !P.combat.buffered && P.state !== 'drink' && (P.state !== 'attack' || P.combat.chainOpen)) { input.push(kind); nextPress = t + .18; swings++; } };
  const thirsty = () => P.hp < P.maxHp * k.drinkAt && P.potions > 0 && P.state !== 'drink', drink = (again: number) => { if (t > drinkTry) { input.push('potion'); drinkTry = t + again; } };
  const nearest = () => { let d = 99; for (const q of g.combat.projectiles) if (q.alive && q.phase === 'flying' && !q.reflected) d = Math.min(d, Math.hypot(q.pos.x - P.pos.x, q.pos.y - 1.2, q.pos.z - P.pos.z)); return d; };

  const TRICKS = {
    mash(s: Hands, dist: number) {
      const heavy = k.heavy ?? 0, near = 2 + .3 * Math.ceil(heavy);
      s.move = [(k.round ?? 0) * (dist > near + 1.2 ? .35 : 1), dist > near ? 1 : 0];
      if (thirsty()) drink(.3);
      else if (dist < near + .7 && t > nextPress && P.state !== 'drink') { input.push(rnd.next() < heavy ? 'heavy' : 'light'); nextPress = t + rnd.range(.14, .26); }
    },
    shield(s: Hands, dist: number) {
      const a = seen, up = nearest() < 99 || (a !== null && B.combat.t > first[a] - .75 && B.combat.t < over[a]), open = !up && (a === null || (a !== 'circlet' && B.combat.t >= over[a]));
      s.block = up && !asleep; s.move = [0, !up && dist > 2.6 ? 1 : 0];
      if (open && thirsty()) drink(1.3); else if (open && swings < k.greed && dist < 2.6 && P.stamina > C.light.stamina * .8) strike('light');
    },
    circle(s: Hands, dist: number) {
      const a = seen, now = B.combat.t, up = nearest() < 99 || (a === 'mace_heavy' && now > first[a] - .13 && now < first[a] + .32), done = a !== null && a !== 'circlet' && now > over[a] - .1;
      s.block = up; if (P.state !== 'attack') s.move = [1, dist > 2.6 ? .7 : dist > 1.9 ? .35 : 0];
      if (!up && thirsty() && (a === null || done)) drink(1.3); else if (!up && (a === null || done) && swings < k.greed && dist < 2.6 && P.stamina > C.light.stamina * .4) strike('light');
    },
    /** answers every blow in its own way, strikes when he is open, keeps its distance meanwhile */
    read(s: Hands, dist: number, dt: number) {
      const c = B.combat, aware = t - attackSeen > k.reaction, shape = c.attack ? B.shapes[c.attack] : null; let danger = false, opening = 0, retreat = false;
      if (B.state === 'attack' && shape && aware && c.attack !== 'circlet') {
        const cancel = eventTime(B.character.animator.meta(c.attack!), 'cancel', .9); let left = false;
        for (const [i, st] of shape.strikes.entries()) {
          const until = (st.contact - c.t) / c.speed, ends = (st.off - c.t) / c.speed; if (ends < 0) continue; left = true;
          // it has learned how far he still steps before the blow lands
          const reach = st.reach + .55 + Math.max(0, travel(shape, c.t, st.contact)), p = plan(plans, `${B.history.length}:${i}`, until > .55);
          if (p.how === 'space') { if (dist < reach + .5) retreat = true; if (until < .25 && dist < reach) p.how = 'block'; }
          if (dist > reach + .4 && until < .3) continue;
          if (p.how === 'parry') { if (!p.done && until - mid <= p.error && until > -.1) { input.push('parry'); p.done = true; } if (until < .8) danger = true; }
          else if (p.how === 'block') { if (until + p.error < .32 && ends > -.12) { s.block = true; danger = true; } else if (until < .6) danger = true; }
          break;
        }
        // the wave of the slam: shield up until it has passed
        if (c.attack === 'mace_heavy' && !left && g.combat.shockwaves.some(q => q.alive && q.radius < dist + 1)) { if (rnd.chance(k.lapse * .1)) wave = 'none'; s.block = wave === 'block'; danger = true; }
        if (!left) opening = (cancel - c.t) / c.speed;
      } else if (B.state === 'stagger' || B.state === 'roar') opening = aware ? 1.2 : 0;
      else if (B.state === 'attack' && c.attack === 'circlet' && dist < 3) opening = .8;

      for (const q of g.combat.projectiles) {
        if (!q.alive || q.phase !== 'flying' || q.reflected) continue;
        const d = Math.hypot(q.pos.x - P.pos.x, q.pos.y - 1.2, q.pos.z - P.pos.z), tti = (d - .75) / CFG.boss.circlet.speed; if (tti > .7) continue;
        const p = plan(circlets, q.id, false); danger = true;
        if (p.how === 'parry') { if (!p.done && tti - mid <= p.error) { input.push('parry'); p.done = true; } } else if (p.how === 'block' && tti + p.error < .3) s.block = true;
      }

      // heal when nothing is coming
      if (!danger && thirsty() && (opening > sip || (B.state === 'pressure' && (dist > 5.5 || (c.wait > .8 && dist > 4))))) drink(1.5);
      const mustFlee = thirsty() && B.state !== 'stagger';

      // strike into an opening. Against somebody who reels, a swing carries it much farther
      let fwd = 0, lat = 0; const reels = B.state === 'stagger', reach = reachMe + (reels ? C.lunge.riposte - C.lunge.far : 0);
      if ((sideTime -= dt) < 0) { side = rnd.sign(); sideTime = rnd.range(1.2, 3); }
      if (opening > .35 && !danger && !mustFlee && k.greed > 0 && swings < k.greed) {
        if (dist > reachMe) fwd = 1;
        if (dist < reach && P.stamina >= C.light.stamina) strike(reels && P.stamina >= C.heavy.stamina && rnd.chance(.5) ? 'heavy' : 'light');
      } else if (retreat || mustFlee) { fwd = -1; lat = side * .35; }
      else if (!danger || !s.block) { fwd = clamp((dist - 4.3) * .8, -1, 1); lat = side * .7; }
      s.move = [lat, fwd];
    },
  };

  return dt => {
    t += dt; const s: Hands = { move: [0, 0], block: false }; input.script = s;
    if (w.flow === 'title' || w.flow === 'retry_prompt') { if (g.flow.t > 1.5 && t > nextPress) { input.push('any'); input.push('retry'); nextPress = t + 2; } return; }
    if (w.flow !== 'fight' || !P.alive) return;

    const dx = B.pos.x - P.pos.x, dz = B.pos.z - P.pos.z;
    if (cam.mode === 'orbit' && t > nextPress) {
      const off = angleTo(cam.info.yaw, yawOf(dx, dz)); if (Math.abs(off) < .5) { input.push('lock'); nextPress = t + .7; } else s.look = [-clamp(off, -1, 1) * 4 * dt, 0];
    }

    // what is he doing? Noticed only after the reaction time
    const key = `${B.history.length}:${B.state}:${B.combat.attack}`; if (key !== attackKey) { attackKey = key; attackSeen = t; if (!k.trick) swings = 0; }
    if (t - attackSeen > k.reaction) { seen = B.combat.attack; if (count !== B.history.length) { count = B.history.length; if (k.trick) swings = 0; asleep = rnd.next() < k.lapse; } }
    TRICKS[k.trick ?? 'read'](s, Math.hypot(dx, dz), dt);
  };
}
