// The numbers of the brief: 21 light hits, 8 full hits, 75 % block, 100 % parry that breaks the sequence, 25 % failed parry, 200 % slam, 75 % shockwave,
// circlets, frontal arc, one hit per swing. Everything is done with the real animations, only positions are set by the test.
import { start, fmt } from './lib.mjs';
const s = await start('combat');
const C = await s.run(() => ({ B: G.CFG.boss, P: G.CFG.player, O: Object.fromEntries(['mace_light', 'mace_heavy', 'circlet', 'stagger'].map(c => [c, G.g.boss.character.animator.meta(c)])), K: Object.fromEntries(['parry', 'light_1', 'heavy_1'].map(c => [c, G.g.player.character.animator.meta(c)])) }));

await s.run(() => {
  const B = () => G.g.boss, P = () => G.g.player;
  /** where a standing man gets hit by a strike of a clip: plays it once without a player near, follows head and haft of the mace */
  T.spot = (attack, kind) => {
    T.fresh({ player: [8, -10, 0], boss: [0, 0, 180], hold: true }); G.g.boss.targets; const seg = { base: P().pos.clone(), tip: P().pos.clone() }; let best = null; G.bossAttack(attack);
    for (let i = 0; i < 900; i++) { const was = B().strike.open && B().strike.kind === kind, q = G.sim(1); if (q.boss.state !== 'attack') break; if (q.boss.striking !== kind && !was) continue; B().character.weapon(seg);   // the picture of hit_off still counts
      for (let k = 4; k <= 10; k++) { const a = k / 10, y = seg.base.y + (seg.tip.y - seg.base.y) * a, x = seg.base.x + (seg.tip.x - seg.base.x) * a, z = seg.base.z + (seg.tip.z - seg.base.z) * a; const d = Math.hypot(x - q.boss.x, z - q.boss.z); if (y > 1.7 || y < .15 || d < 1.7) continue; const score = Math.abs(y - 1) - k * .02; if (!best || score < best.score) best = { score, t: q.boss.t, dx: x - q.boss.x, dz: z - q.boss.z, yaw: q.boss.yaw, y }; } }
    return best && { t: best.t, ahead: best.dx * Math.sin(best.yaw) + best.dz * Math.cos(best.yaw), side: best.dx * -Math.cos(best.yaw) + best.dz * Math.sin(best.yaw), y: best.y };
  };
  /** one attack against a knight standing at that spot. act(t) is called with the clip time before every step */
  T.duel = (attack, spot, act, o = {}) => {
    T.fresh({ player: [8, -10, 0], boss: [0, 0, 180], hold: true }); if (o.hp) G.set({ hp: o.hp }); G.bossAttack(attack); let put = false, seen = 'attack', over = -1, at = null; const st = [];
    for (let i = 0; i < 1200; i++) { const b = G.state().boss;
      if (!put && b.t >= spot.t - .75) { put = true; const y = b.yaw, x = b.x + Math.sin(y) * spot.ahead - Math.cos(y) * spot.side, z = b.z + Math.cos(y) * spot.ahead + Math.sin(y) * spot.side; G.teleport({ player: [x, z, Math.atan2(b.x - x, b.z - z) / T.deg + (o.turned ?? 0)] }); }
      if (o.stamina) G.set({ stamina: 100 }); if (put && b.state === 'attack') act?.(b.t); const q = G.sim(1); if (q.boss.state !== seen) { st.push(q.boss.state); seen = q.boss.state; }
      if (at === null && G.hits().length) at = b.t; if (q.boss.state !== 'attack' && over < 0) over = i; if (over >= 0 && i > over + (o.after ?? 10)) break; }
    G.input(null); return { hits: G.hits().filter(h => h.target === 'player').map(h => ({ k: h.kind, o: h.outcome, d: h.damage, p: h.point, dir: h.dir, lethal: h.lethal })), states: st, at, hp: G.state().player.hp, sta: G.state().player.stamina, events: G.log.map(e => e.k + (e.phase ? ':' + e.phase : '')) };
  };
});

s.section('the knight strikes');
{
  const r = await s.run(() => { const o = {}; T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 1.9, 180] }); G.press('lock'); G.sim(30); G.clearLog(); let i = 0; const hp = [];
    for (; i < 6000 && G.state().boss.state !== 'dead'; i++) { const q = G.state(); if (!q.player.buffered && i % 4 === 0) G.press('light'); G.set({ stamina: 100 }); if (q.dist < 1.6 && q.player.state !== 'attack') G.teleport({ player: [0, 0, 0] }); const n = G.hits().length; G.sim(1); if (G.hits().length > n) hp.push(G.state().boss.hp); }
    const h = G.hits(); o.n = h.length; o.lethal = h.findIndex(e => e.lethal) + 1; o.dmg = [...new Set(h.map(e => e.damage))]; o.hp = hp; o.swings = T.log('player:attack').length; o.death = T.log('boss:death').length; o.flow = G.state().flow;
    // never two hits between two swings
    let since = 0, double = 0; for (const e of G.log) { if (e.k === 'player:attack') since = 0; if (e.k === 'hit' && ++since > 1) double++; } o.double = double; o.sec = i / 60; return o; });
  s.ok('Oswald falls with the 21st light hit', r.lethal === 21 && r.n === 21 && r.death === 1 && r.flow === 'victory', `${r.n} hits of ${r.dmg}, ${r.swings} swings, ${r.sec.toFixed(0)} s`);
  s.ok('his health goes down by 100 each time', r.hp.every((h, i) => h === 2100 - 100 * (i + 1))); s.ok('one swing never hits twice', r.double === 0);
}
{
  const r = await s.run(() => { const o = {}; const one = (kind, d, dt = 1 / 60) => { T.fresh({ hold: true, player: [0, 0, 0], boss: [0, d, 180] }); G.press('lock'); G.sim(30); G.teleport({ player: [0, 0, 0], boss: [0, d, 180] }); G.sim(2); G.clearLog(); G.press(kind); let win = null, inside = true; for (let t = 0; t < 2; t += dt) { const n = G.hits().length, a = G.state().player; G.sim(1, dt); const b = G.state().player; if (G.hits().length > n) { const m = G.g.player.character.animator.meta(b.clip), on = m.events.find(e => e.n === 'hit_on').t, off = m.events.find(e => e.n === 'hit_off').t; win = [a.t, on, off]; inside = b.t >= on - 1e-6 && a.t <= off + 1e-6; } } return { hits: G.hits(), win, inside }; };
    // the rule is measured where the blade can reach him, the reach itself is a check of its own. A clip whose blow comes after its hit_off gets a longer window here
    let H = 2.1, heavy = one('heavy', H); const closer = () => { while (!heavy.hits.length && H > 1.4) heavy = one('heavy', H -= .1); }; o.reach = heavy.hits.length === 1; closer();
    o.H = heavy.hits.length ? H : 0; if (!o.H) { G.g.player.character.animator.meta('heavy_1').events.find(e => e.n === 'hit_off').t += .25; H = 2.2; closer(); }
    const near = one('light', 1.9), far = one('light', 4.5);
    o.light = near.hits.map(h => h.damage); o.heavy = heavy.hits.map(h => h.damage); o.far = far.hits.length; o.inside = near.inside && heavy.inside; o.win = near.win;
    // contact: on his body, near the blade, along the swing
    const h = near.hits[0], p = G.g.player.pos.clone().fromArray(h.point); o.point = h.point; o.dir = h.dir; o.len = Math.hypot(...h.dir);
    T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 1.9, 180] }); G.press('lock'); G.sim(32); G.press('light'); let gap = null; for (let i = 0; i < 90; i++) { const n = G.hits().length; G.sim(1); if (G.hits().length > n) { p.fromArray(G.hits()[n].point); gap = Math.min(...G.g.combat.bossBody.capsules.map(c => { const ab = c.b.clone().sub(c.a), t = Math.max(0, Math.min(1, p.clone().sub(c.a).dot(ab) / ab.lengthSq())); return Math.abs(p.distanceTo(c.a.clone().addScaledVector(ab, t)) - c.r); })); break; } } o.gap = gap;
    // the same swing at 20, 30, 60, 120 and 144 pictures per second
    o.rates = [20, 30, 60, 120, 144].map(f => one('light', 1.9, 1 / f).hits.length + '/' + one('heavy', H, 1 / f).hits.length); return o; });
  s.ok('a heavy attack hurts twice as much', r.light.join() === '100' && r.heavy.join() === String(C.P.heavy.damage), `light ${r.light}, heavy ${r.heavy}`); s.ok('and reaches him from 2.1 m (clip)', r.reach, r.H ? `reaches ${fmt(r.H)} m` : 'the blade passes only after hit_off'); s.ok('only between hit_on and hit_off', r.inside, r.win?.map(fmt).join(' '));
  s.ok('nothing at 4.5 m', r.far === 0); s.ok('the point of contact lies on his body', r.gap !== null && r.gap < .25, `${fmt(r.gap)} m from the surface`); s.ok('with a direction', Math.abs(r.len - 1) < .01, r.dir.map(fmt).join(' '));
  s.ok('same result at 20, 30, 60, 120, 144 fps', r.rates.every(x => x === '1/1'), r.rates.join(' '));
}
s.section('Oswald strikes a knight who does nothing, blocks, parries, parries wrongly');
const KINDS = [['mace_light', 'mace_down', 1], ['mace_light', 'mace_up', 1], ['mace_light', 'mace_circle', 1], ['mace_heavy', 'mace_slam', 2]];
for (const [attack, kind, full] of KINDS) {
  const r = await s.run(([attack, kind]) => { const spot = T.spot(attack, kind); if (!spot) return null; const o = { spot }; const first = x => x.hits.find(h => h.k === kind);
    const plain = T.duel(attack, spot); o.plain = first(plain); if (!o.plain) return o; o.at = plain.at;
    const blocked = T.duel(attack, spot, () => G.input({ block: true }), { stamina: true }); o.block = first(blocked); o.blockStates = blocked.states; o.blockEvents = blocked.events; o.blockHits = blocked.hits.map(h => h.k);
    // press the parry earlier and earlier
    o.window = []; for (let k = -3; k <= 40; k++) { let done = false; const at = plain.at - k / 60, x = T.duel(attack, spot, t => { if (!done && t >= at) { done = true; G.press('parry'); } }, { stamina: true, after: 4 }), h = first(x); if (h) o.window.push([k, h.o, h.d, x.states[0], x.hits.indexOf(h) === x.hits.length - 1]); if (k === 9) o.parry = { ...h, states: x.states, events: x.events }; }
    return o; }, [attack, kind]);
  if (!r?.plain) { s.ok(`${kind} can hit a standing man (clip)`, false, r ? JSON.stringify(r) : 'the mace never comes near him between hit_on and hit_off'); continue; }
  s.ok(`${kind}: ${full * 100} damage`, r.plain.o === 'hit' && r.plain.d === full * 100, `standing ${fmt(r.spot.ahead)} m in front, ${fmt(r.spot.side)} m to the side, clip time ${fmt(r.at)}`);
  s.ok(`${kind} blocked: ${full * 25}`, r.block?.o === 'blocked' && Math.abs(r.block.d - full * 25) < 1e-6, r.block && fmt(r.block.d)); s.ok('... and the attack follows through', r.blockStates[0] === 'pressure' && !r.blockEvents.includes('boss:stagger'), `then ${r.blockStates[0]}, hits ${r.blockHits.join(' ')}`);
  const par = r.window.filter(w => w[1] === 'parried'), late = r.window.filter(w => w[1] === 'parry_failed'), run = par.length ? par.at(-1)[0] - par[0][0] + 1 : 0;
  s.ok(`${kind} parried: nothing gets through, the sequence is over`, par.length > 4 && run === par.length && par.every(w => w[2] === 0 && w[3] === 'stagger' && w[4]), `works when pressed ${par.length ? `${(par[0][0] / 60 * 1000).toFixed(0)} to ${(par.at(-1)[0] / 60 * 1000).toFixed(0)} ms before the blow` : '-'} (${(par.length / 60 * 1000).toFixed(0)} ms wide)`);
  s.ok(`${kind} parried badly: ${full * 75}`, late.length > 0 && late.every(w => Math.abs(w[2] - full * 75) < 1e-6), `${late.length} of the tries, ${late[0]?.[2]}`);
}
s.section('the answer to a parry');
{
  const r = await s.run(() => { const B = G.g.boss, P = G.g.player, out = []; const ev = (c, n, k) => B.character.animator.meta(c).events.find(e => e.n === n && (!k || e.data?.k === k)).t;
    for (const [attack, kind] of [['mace_light', 'mace_down'], ['mace_light', 'mace_up'], ['mace_light', 'mace_circle'], ['mace_heavy', 'mace_slam']]) for (const d of [1.8, 2.8, 3.6]) for (const sw of ['light', 'heavy']) {
      // he stands where he shall stand when it is this blow's turn, parries it, and presses the button until something happens
      // `when` = clip time of the contact, found by standing there without doing anything
      const late = kind === 'mace_up' ? ev(attack, 'hit_off') + .02 : kind === 'mace_circle' ? 2.22 : 0, go = when => { T.fresh({ hold: true, player: [0, -2, 0], boss: [0, -2 + d, 180] }); G.press('lock'); G.sim(40); const place = () => { const y = B.yaw; G.teleport({ player: [B.pos.x + Math.sin(y) * d, B.pos.z + Math.cos(y) * d, y / T.deg + 180] }); G.g.cam.lockOn(B.targets[0]); }; place(); G.sim(1); G.clearLog(); G.bossAttack(attack); let put = !late, done = false, at = null; if (late) G.teleport({ player: [9, 9, 0] });
        for (let i = 0; i < 500; i++) { const c = B.combat; if (!put && c.t >= late) { put = true; place(); } if (when === null && G.hits().some(h => h.kind === kind)) return c.t; if (when !== null && !done && c.t >= when - .14) { done = true; G.press('parry'); } if (at === null && B.state === 'stagger') at = G.state().t; if (at !== null && B.state === 'stagger' && P.state !== 'attack' && !P.combat.buffered) G.press(sw); G.set({ stamina: 100, hp: 800 }); G.sim(1); if (at !== null && (B.state !== 'stagger' || G.hits().some(h => h.target === 'boss'))) break; } return at; };
      const at = go(go(null)), h = G.hits().find(e => e.target === 'boss'); out.push({ what: `${kind} at ${d} m, ${sw}`, sw, t: h && at !== null ? h.t - at : null, swings: at === null ? 0 : G.log.filter(e => e.k === 'player:attack' && e.t >= at - .01).length }); } return out; });
  // and the first blow of either attack from wherever he began it, up to the last finger's breadth of his reach
  r.push(...await s.run(() => { const B = G.g.boss, P = G.g.player, out = []; for (const [attack, kind] of [['mace_light', 'mace_down'], ['mace_heavy', 'mace_slam']]) for (let d = 1.4; d < 5.3; d += .2) for (const sw of ['light', 'heavy']) { T.fresh({ hold: true, player: [0, -2, 0], boss: [0, -2 + d, 180] }); G.press('lock'); G.sim(40); G.teleport({ player: [0, -2, 0], boss: [0, -2 + d, 180] }); G.sim(1); G.clearLog(); G.bossAttack(attack); const on = B.shapes[attack].strikes[0].on; let done = false, at = null;
        for (let i = 0; i < 400; i++) { if (!done && B.combat.t >= on - .1) { done = true; G.press('parry'); } if (at === null && B.state === 'stagger') at = G.state().t; if (at !== null && P.state !== 'attack' && !P.combat.buffered) G.press(sw); G.set({ stamina: 100, hp: 800 }); G.sim(1); if (at !== null && (B.state !== 'stagger' || G.hits().some(h => h.target === 'boss'))) break; }
        const h = G.hits().find(e => e.target === 'boss'); out.push({ what: `${kind} begun at ${d.toFixed(1)} m, ${sw}`, sw, t: h && at !== null ? h.t - at : null, swings: at === null ? 0 : G.log.filter(e => e.k === 'player:attack' && e.t >= at - .01).length }); } return out; }));
  const no = r.filter(x => x.t === null || x.swings !== 1), slow = r.filter(x => x.t > (x.sw === 'light' ? .45 : .75)), top = k => Math.max(...r.filter(x => x.sw === k).map(x => x.t ?? 9)); s.ok('the first swing lands, after every blow, from every distance', no.length === 0, no.map(x => x.what).join('; ') || `${r.length} cases`); s.ok('at once', slow.length === 0, `light after ${fmt(top('light'))} s, heavy after ${fmt(top('heavy'))} s at most`);
}
s.section('guarding only works towards the front');
{
  // what the eye sees: the blow stops at the shield. old = true plays it as if the slam ran on while it fades out, so that the check is known to notice.
  // mace: the one in his real hand, a PREPARE script may have put another function in the place of ch.weapon
  const r = await s.run(() => { const ch = G.g.boss.character, an = ch.animator, play = an.play, V = G.g.player.pos.constructor, seg = { base: new V(), tip: new V() }, mace = Object.getPrototypeOf(ch).weapon ?? ch.weapon, set = () => { T.fresh({ hold: true, player: [0, -2, 0], boss: [0, 1.4, 180] }); G.set({ stamina: 100 }); G.clearLog(); G.bossAttack('mace_heavy'); }, met = () => G.hits().filter(h => h.target === 'player')[0];
    let at = 0; set(); while (!met() && at < 600) { G.sim(1); at++; }
    const fall = old => { if (old) an.play = function (c, o) { if (o?.speed !== 0) play.call(this, c, o); }; set(); let y = null, low = 0, t0 = 0; for (let i = 0; i < 700; i++) { if (i === at - 9) G.press('parry'); const q = G.sim(1); mace.call(ch, seg); if (y === null) { if (met()) { y = seg.tip.y; t0 = q.t; } } else if (q.t - t0 > .1) break; else low = Math.max(low, y - seg.tip.y); } delete an.play; return { outcome: met()?.outcome, low }; };
    return { now: fall(false), old: fall(true) }; });
  s.ok('a parried slam stops at the shield instead of going on through the knight', r.now.outcome === 'parried' && r.now.low < .6, `the head falls another ${fmt(r.now.low)} m in the next tenth of a second`);
  s.ok('and this check would notice it', r.old.outcome === 'parried' && r.old.low > 1, `${fmt(r.old.low)} m if the slam runs on`);
}
{
  const r = await s.run(() => { const o = { block: [], parry: [] }; for (let a = 0; a <= 180; a += 10) for (const side of [1, -1]) { T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 9, 180] }); G.input({ block: true }); G.sim(12); G.set({ stamina: 100 }); const V = G.g.player.pos.clone(), src = V.clone(), y = a * side * T.deg; src.x += Math.sin(y) * 3; src.z += Math.cos(y) * 3; o.block.push([a, G.g.combat.strikePlayer('mace_down', V.clone().setY(1), V.clone().set(0, -1, 0), src)]);
      T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 9, 180] }); G.press('parry'); G.sim(Math.round(G.g.player.character.animator.meta('parry').events.find(e => e.n === 'parry_on').t * 60) + 4); o.parry.push([a, G.g.combat.strikePlayer('mace_down', V.clone().setY(1), V.clone().set(0, -1, 0), src)]); }
    return o; });
  const half = C.P.blockArcDeg / 2, right = (l, good) => l.every(([a, x]) => a === half || (a < half) === (x === good));
  s.ok(`the shield covers ${C.P.blockArcDeg} degrees`, right(r.block, 'blocked'), `blocked up to ${Math.max(...r.block.filter(x => x[1] === 'blocked').map(x => x[0]))} deg off, hit from ${Math.min(...r.block.filter(x => x[1] === 'hit').map(x => x[0]))}`); s.ok('so does a parry', right(r.parry, 'parried'));
}
s.section('eight full hits');
{
  const r = await s.run(() => { T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 4, 180] }); const hp = []; for (let i = 0; i < 8; i++) { G.sim(140); const V = G.g.player.pos.clone(); G.g.combat.strikePlayer('mace_down', V.clone().setY(1), V.clone().set(0, 0, -1), G.g.boss.pos); hp.push(G.state().player.hp); } const h = G.hits(); return { hp, lethal: h.findIndex(e => e.lethal) + 1, state: G.state().player.state, death: T.log('player:death').length, flow: G.state().flow }; });
  s.ok('he survives seven and dies of the eighth', r.hp.join() === '700,600,500,400,300,200,100,0' && r.lethal === 8 && r.state === 'dead' && r.death === 1 && r.flow === 'defeat', r.hp.join(' '));
}
s.section('the shockwave of the slam');
{
  const r = await s.run(() => { const o = {}; const at = (d, act, z0 = 0) => { T.fresh({ hold: true, player: [0, z0, 0], boss: [0, z0 + d, 180] }); G.set({ immortal: true }); G.bossAttack('mace_heavy'); let ring = null, r0 = null; for (let i = 0; i < 700; i++) { const q = G.state(); act?.(q); G.sim(1); const w = G.state().shockwaves[0]; if (w) { ring = ring ?? { x: w.x, z: w.z, t: G.state().t, r: w.radius }; r0 = { r: w.radius, t: G.state().t }; } if (G.state().boss.state !== 'attack' && !G.state().shockwaves.length) break; } G.input(null);
      return { hits: G.hits().map(h => [h.kind, h.outcome, h.damage]), speed: ring && r0.t > ring.t ? (r0.r - ring.r) / (r0.t - ring.t) : 0, center: ring && Math.hypot(ring.x, ring.z - z0 - d), max: r0?.r, imp: T.log('boss:impact')[0]?.point, wave: T.log('shockwave').length }; };
    o.mid = at(8.5); o.close = at(2.6); o.block = at(8.5, () => { G.input({ block: true }); G.set({ stamina: 100 }); }); o.far = at(20, null, -11);
    // parry: when the ring is about to arrive
    let done = false; const on = G.g.player.character.animator.meta('parry').events.find(e => e.n === 'parry_on').t; o.parry = at(9, q => { const w = q.shockwaves[0]; if (w && !done) { const gap = Math.hypot(w.x - q.player.x, w.z - q.player.z) - w.radius; if (gap / 11 < on + .12) { done = true; G.press('parry'); } } }); o.parryState = T.log('boss:stagger').length; return o; });
  s.ok('75 damage at 8.5 m', r.mid.hits.length === 1 && r.mid.hits[0][0] === 'shockwave' && r.mid.hits[0][2] === 75, JSON.stringify(r.mid.hits)); s.near('the ring grows (m/s)', r.mid.speed, C.B.shockwave.speed, .4); s.ok('from the place where the mace struck', r.mid.imp && r.mid.center > 1.5, `${fmt(r.mid.center)} m in front of him`);
  s.ok('blocked 18.75', r.block.hits[0]?.[1] === 'blocked' && r.block.hits[0][2] === 18.75, JSON.stringify(r.block.hits)); s.ok('parried 0, without throwing Oswald off balance', r.parry.hits[0]?.[1] === 'parried' && r.parry.hits[0][2] === 0 && r.parryState === 0, JSON.stringify(r.parry.hits));
  s.ok('whoever is hit by the mace itself is spared by its wave', r.close.hits.length === 1 && r.close.hits[0][0] === 'mace_slam' && r.close.hits[0][2] === 200, JSON.stringify(r.close.hits)); s.ok('it ends', r.far.hits.length === 0 && r.far.wave === 1, `at ${fmt(r.far.max)} m`);
}
{
  // when he cannot turn any more the knight stands beside his line, shield up and towards him: the ring starts beside or behind the knight
  const r = await s.run(() => { const B = G.g.boss, off = B.character.animator.meta('mace_heavy').events.find(e => e.n === 'track_off').t, list = []; for (const side of [40, -40, 65, -65]) for (const d of [1.8, 2.4, 3]) { T.fresh({ hold: true, player: [0, -2, 0], boss: [0, -2 + d, 180] }); G.press('lock'); G.sim(40); G.input({ block: true }); G.clearLog(); G.bossAttack('mace_heavy'); let put = false; for (let i = 0; i < 200; i++) { if (!put && B.combat.t > off + .02) { put = true; const y = B.yaw + side * T.deg; G.teleport({ player: [B.pos.x + Math.sin(y) * d, B.pos.z + Math.cos(y) * d, y / T.deg + 180] }); G.g.cam.lockOn(B.targets[0]); } G.set({ stamina: 100 }); G.sim(1); } G.input(null); list.push(...G.hits().map(h => `${h.kind} ${h.outcome}`)); } return list; });
  s.ok('aside of the mace, shield towards him: the wave is blocked, although it starts beside or behind the knight', r.length === 12 && r.every(x => x === 'shockwave blocked'), `${r.filter(x => x === 'shockwave blocked').length} of 12 blocked${r.filter(x => x !== 'shockwave blocked').map(x => ', ' + x).join('')}`);
}
{
  const r = await s.run(() => { const o = {}; const dies = (attack, when, d = 6) => { T.fresh({ hold: true, player: [0, -4, 0], boss: [0, -4 + d, 180] }); G.set({ hp: 60 }); G.bossAttack(attack); let done = false; for (let i = 0; i < 500; i++) { G.sim(1); const q = G.state(); if (!done && when(q)) { done = true; o.alive = q.shockwaves.length + q.projectiles.length; G.kill('boss'); } } const q = G.state(); return { hp: q.player.hp, state: q.player.state, flow: q.flow, running: o.alive }; };
    return { wave: dies('mace_heavy', q => q.shockwaves.length > 0), circlet: dies('circlet', q => q.projectiles.some(c => c.phase === 'flying'), 9), blow: dies('mace_light', q => q.boss.striking === 'mace_down', 2.4) }; });
  s.ok('nothing of his hurts any more once he is dead', Object.values(r).every(x => x.hp === 60 && x.state !== 'dead' && x.flow === 'victory') && r.wave.running === 1 && r.circlet.running > 0, Object.entries(r).map(([k, x]) => `${k}: ${x.hp} hp, ${x.flow}`).join('; '));
}
s.section('golden circlets');
{
  const r = await s.run(() => { const o = {}; const shoot = (d, act, set) => { T.fresh({ hold: true, player: [0, -5, 0], boss: [0, -5 + d, 180] }); G.set({ immortal: true }); G.press('lock'); G.sim(50); G.clearLog(); set?.(); G.bossAttack('circlet'); const dirs = {}, turn = {}, fly = {}; for (let i = 0; i < 480; i++) { act?.(G.state(), i); G.sim(1); for (const c of G.state().projectiles) if (c.phase === 'flying' && !c.reflected) { const l = Math.hypot(c.vx, c.vy, c.vz), v = [c.vx / l, c.vy / l, c.vz / l], p = dirs[c.id]; if (p) turn[c.id] = Math.max(turn[c.id] ?? 0, Math.acos(Math.min(1, p[0] * v[0] + p[1] * v[1] + p[2] * v[2])) * 60); dirs[c.id] = v; fly[c.id] = l; } } G.input(null);
      return { order: G.log.filter(e => /circlet:(conjure|shoot)/.test(e.k)).map(e => e.k.slice(8, 9)).join(''), times: T.log('circlet:shoot').map(e => e.t), hits: G.hits().map(h => [h.target, h.kind, h.outcome, h.damage]), turn: Math.max(...Object.values(turn)), speed: Object.values(fly)[0], burst: T.log('circlet:burst').map(e => e.by), alive: G.state().projectiles.length, boss: G.state().boss.hp, stagger: T.log('boss:stagger').length }; };
    o.stand = shoot(8); o.block = shoot(8, () => G.input({ block: true })); o.strafe = shoot(8, () => G.input({ move: [1, 0] }));
    const near = q => Math.min(...q.projectiles.filter(c => c.phase === 'flying' && !c.reflected).map(c => Math.hypot(c.x - q.player.x, c.z - q.player.z)), 99); let was = 99, go = 0; o.dodge = shoot(8, q => { const n = near(q); if (n < 2.8 && was >= 2.8) go = 24; was = n; G.input({ move: [go-- > 0 ? 1 : 0, 0] }); });
    const on = G.g.player.character.animator.meta('parry').events.find(e => e.n === 'parry_on').t; let cool = 0; o.parry = shoot(8, q => { G.set({ stamina: 100 }); if (--cool < 0 && (near(q) - .7) / 8.5 < on + .1) { cool = 40; G.press('parry'); } }); return o; });
  s.ok('three, one after the other', r.stand.order === 'cscscs', r.stand.times.map((t, i, a) => i ? '+' + (t - a[i - 1]).toFixed(2) + ' s' : '').join(' ')); s.ok('75 damage each to somebody who stands still', r.stand.hits.length === 3 && r.stand.hits.every(h => h[3] === 75), r.stand.hits.map(h => h[3]).join(' '));
  s.ok('blocked 18.75 each', r.block.hits.length === 3 && r.block.hits.every(h => h[2] === 'blocked' && h[3] === 18.75), r.block.hits.map(h => h[3]).join(' ')); s.ok('they follow somebody who just walks on', r.strafe.hits.length >= 2, `${r.strafe.hits.length} of 3 hit`); s.ok('a step aside at the last moment beats them', r.dodge.hits.length <= 1, `${r.dodge.hits.length} of 3 hit`);
  s.ok('they turn with a limited rate', r.strafe.turn < C.B.circlet.turnRate * 1.05, `${fmt(r.strafe.turn)} rad/s, limit ${C.B.circlet.turnRate}`);
  const back = r.parry.hits.filter(h => h[0] === 'boss'); s.ok('parried 0, and they fly back at him', r.parry.hits.filter(h => h[2] === 'parried').length === 3 && back.length === 3 && back.every(h => h[3] === C.B.circlet.reflectDamage * 100) && r.parry.stagger === 0, `${back.length} came back for ${back[0]?.[3]}`); s.ok('none is left over', [r.stand, r.block, r.strafe, r.dodge, r.parry].every(x => x.alive === 0), r.stand.burst.join(' '));
}
s.section('what a blow does to the knight');
{
  const r = await s.run(() => { const o = {}; const hit = (kind, before) => { T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 3, 180] }); before?.(); const V = G.g.player.pos.clone(); G.g.combat.strikePlayer(kind, V.clone().setY(1), V.clone().set(0, 0, -1), G.g.boss.pos); };
    hit('mace_down'); o.light = G.state().player.state; const z0 = G.state().player.z; const V = G.g.player.pos.clone(); o.twice = G.g.combat.strikePlayer('mace_up', V.clone(), V.clone().set(0, 0, -1), G.g.boss.pos); G.sim(50); o.pushed = z0 - G.state().player.z;
    hit('mace_slam'); o.slam = G.state().player.state; let safe = true, t = 0; for (; t < 400 && G.state().player.state === 'knockdown'; t++) { if (!G.state().player.untouchable && !G.state().player.free) safe = false; G.input({ move: [1, 0] }); G.sim(1); } o.down = t / 60; o.safe = safe; G.input(null);
    hit('mace_down', () => { G.set({ hp: 400 }); G.press('potion'); G.sim(15); }); o.drink = [G.state().player.potions, G.state().player.state, T.log('player:drink').map(e => e.phase).join()];
    hit('mace_down', () => { G.input({ block: true }); G.sim(20); G.set({ stamina: 1 }); }); o.broken = [G.state().player.state, T.log('player:guardbreak').length, G.hits()[0].damage]; G.input(null); G.sim(120); o.after = G.state().player.state;
    hit('mace_down', () => { G.input({ block: true }); G.sim(20); }); o.blocked = [G.state().player.state, 100 - G.state().player.stamina]; G.sim(80); o.still = G.state().player.state; G.input(null); return o; });
  s.ok('a normal blow staggers him and pushes him back', r.light === 'hurt' && r.pushed > .15, `${fmt(r.pushed)} m`); s.ok('no second hit in the same moment', r.twice === null); s.ok('the slam throws him to the ground, where he is safe', r.slam === 'knockdown' && r.safe && r.down > .5, `${fmt(r.down)} s`);
  s.ok('a blow interrupts drinking, the potion is not lost', r.drink.join('|') === '5|hurt|start,interrupted', r.drink.join(' ')); s.ok('without stamina the guard is smashed', r.broken[0] === 'guardbreak' && r.broken[1] === 1 && r.broken[2] === 25 && r.after === 'idle', r.broken.join(' ')); s.ok('with stamina the shield stays up', r.blocked[0] === 'block' && r.still === 'block', `cost ${fmt(r.blocked[1])} stamina`);
}
await s.end();
