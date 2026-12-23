// From the title to the retry and round again: order of things, clean restarts, no leaks, pause, style swap in every state.
import fs from 'node:fs';
import { start, fmt } from './lib.mjs';
const s = await start('flow', { skip: false }), p = s.page;
await s.run(() => { G.clearLog(); T.style = () => { const a = G.state().style; G.press('style'); G.sim(1); const b = G.state().style; G.press('style'); G.sim(1); return a !== b && G.state().style === a; }; T.to = (f, max = 30) => { let t = 0; while (G.state().flow !== f && t < max) { G.sim(1); t += 1 / 60; } return G.state().flow === f ? t : -1; }; T.clean = () => { const q = G.state(); return [q.player.hp, q.player.stamina > 99, q.player.potions, q.boss.hp, q.boss.phase, q.projectiles.length + q.shockwaves.length].join(); }; });

s.section('the first evening');
{
  const r = await s.run(() => { const o = { title: G.state().flow, mode: G.state().cam.mode, boss: G.state().boss.state }; G.sim(60); o.styleTitle = T.style(); o.still = G.state().flow; const f0 = G.state(); G.press('light'); G.sim(2); o.intro = G.state().flow; const z0 = G.state().player.z; let shots = 0, last = null; const seen = new Set(); let t = 0, move = 0, prev = null; o.styleIntro = T.style(); void f0; void prev; void move;
    G.input({ move: [1, 0], block: true }); while (G.state().flow === 'intro' && t < 30) { const q = G.sim(1); t += 1 / 60; seen.add(q.boss.state); const c = q.cam; if (last && Math.hypot(c.x - last.x, c.y - last.y, c.z - last.z) > 1.5) shots++; last = c; } G.input(null); o.sec = t; o.shots = shots; o.states = [...seen]; o.walked = G.state().player.z - z0; o.side = Math.abs(G.state().player.x); o.end = G.state(); o.log = G.log.filter(e => /^(flow|gate|boss:rise|reset)$/.test(e.k)).map(e => e.k + (e.state ? ':' + e.state : e.open !== undefined ? ':' + e.open : '')); return o; });
  s.ok('title with Oswald on his knees', r.title === 'title' && r.mode === 'cinematic' && r.boss === 'dormant'); s.ok('any button begins the entrance, changing the style does not', r.still === 'title' && r.intro === 'intro' && r.styleTitle && r.styleIntro);
  s.ok('the knight walks in through the gate, controls are off', r.walked > 4 && r.side < .3, `${fmt(r.walked)} m`); s.ok('several shots, then the fight', r.shots >= 2 && r.end.flow === 'fight', `${r.shots} cuts, ${fmt(r.sec)} s`); s.ok('Oswald rises', r.states.includes('rise') && r.end.boss.state === 'pressure', r.states.join(' > '));
  s.ok('in this order', r.log.join(' ').replace(/^reset /, '') === 'reset gate:true flow:intro gate:false boss:rise flow:fight' || /gate:true.*flow:intro.*gate:false.*boss:rise.*flow:fight/.test(r.log.join(' ')), r.log.join(' ')); s.ok('orbit camera behind the knight at the start', r.end.cam.mode === 'orbit' && Math.abs(r.end.cam.yaw) < .3, r.end.cam.mode);
  const c = await s.run(() => { const z = G.state().player.x; G.g.boss.pause(9); G.input({ move: [1, 0] }); G.sim(30); G.input(null); return Math.abs(G.state().player.x - z); }); s.ok('now the player has control', c > .8, `${fmt(c)} m in half a second`);
}
s.section('victory and defeat');
{
  const r = await s.run(() => { const o = {}; const end = who => { const q = { style: [] }; G.g.boss.pause(99); G.kill(who); G.sim(1); q.flow = G.state().flow; q.style.push(T.style()); G.press('any'); G.sim(30); q.early = G.state().flow; q.wait = T.to('retry_prompt', 12); q.style.push(T.style()); q.stays = (G.sim(200), G.state().flow); const n0 = T.log('player:attack').length; for (const c of ['any', 'light', 'confirm']) { G.press(c); G.sim(50); } q.deaf = G.state().flow; const z = G.state().player; G.input({ move: [0, -1] }); G.sim(40); G.input(null); const y = G.state().player; q.walked = Math.hypot(y.x - z.x, y.z - z.z); q.swung = T.log('player:attack').length - n0; G.press('pause'); G.sim(1); q.paused = G.state().paused; G.press('retry'); G.sim(2); q.held = G.state().flow; G.g.flow.pause(false); G.sim(2); G.press('retry'); G.sim(2); q.next = G.state().flow; q.intro = T.to('fight', 20); q.clean = T.clean(); q.states = [G.state().player.state, G.state().boss.state, G.state().cam.mode]; return q; };
    o.win = end('boss'); o.lose = end('player'); return o; });
  // both endings follow core/config.ending.ts: nothing may press them away before the words have been read
  const E = await s.run(() => G.CFG.ending);
  for (const [k, v] of [['victory', r.win], ['defeat', r.lose]]) { s.ok(`${k}: words, then the prompt`, v.flow === k && v.early === k && Math.abs(v.wait + .5 - E[k].prompt) < .15 && E[k].prompt > E[k].words + 2, `prompt after ${fmt(v.wait + .5)} s`); s.ok('... which waits for Space or the cross, and for nothing else', v.stays === 'retry_prompt' && v.deaf === 'retry_prompt' && v.next === 'intro', `${v.deaf} > ${v.next}`); s.ok(k === 'victory' ? '... and meanwhile the victor walks and strikes as he likes' : '... and the dead lies still', k === 'victory' ? v.walked > .8 && v.swung > 0 : v.walked < .05 && v.swung === 0, `${fmt(v.walked)} m`); s.ok('... pause works there too', v.paused && v.held === 'retry_prompt'); s.ok('... and leads to a fresh fight', v.intro > 0 && v.intro < 6 && v.clean === '800,true,5,2100,1,0' && v.states[1] === 'pressure' && v.states[2] === 'orbit', `after ${fmt(v.intro)} s: ${v.clean}`); s.ok('... style swap works in both states', v.style.every(Boolean)); }
}
s.section('the entrance can be skipped, but not lost');
{
  const r0 = await s.run(() => {
    const o = {}, F = G.g.flow, asks = () => T.log('skip:ask').length, begin = () => { F.long = true; F.title(); G.sim(80); G.clearLog(); G.press('any'); G.sim(1); };
    begin(); o.a = G.state().flow; G.sim(6); G.press('any'); G.sim(20); o.double = [G.state().flow, asks()];                                        // a double click at the title
    G.press('any'); G.sim(1); o.first = [G.state().flow, asks()]; G.sim(200); G.press('any'); G.press('any'); G.sim(1); o.again = [G.state().flow, asks()];   // 3.3 s later: asks once more, two buttons at once are one press
    G.sim(60); const q0 = G.state(); G.press('any'); G.sim(1); const q = G.state(), e = G.w.arena.data.playerEntry; o.second = q.flow; o.place = Math.hypot(q.player.x - e.x, q.player.z - e.z); o.boss = q.boss.state; o.walking = q0.player.state; return o; });
  s.ok('a double click at the title does not touch it', r0.a === 'intro' && r0.double[0] === 'intro' && r0.double[1] === 0, r0.double); s.ok('the first press only asks', r0.first[0] === 'intro' && r0.first[1] === 1, r0.first); s.ok('... and again when three seconds have gone by', r0.again[0] === 'intro' && r0.again[1] === 2, r0.again);
  s.ok('the second press within three seconds skips it, the knight stands in the hall', r0.second === 'fight' && r0.place < .1 && r0.boss === 'pressure', `${r0.second}, ${fmt(r0.place)} m`);
}
{
  const r = await s.run(() => { G.kill('player'); T.to('retry_prompt', 12); G.sim(40); G.press('retry'); G.sim(30); const a = G.state().flow; G.press('any'); G.sim(3); const q = G.state(); return { a, b: q.flow, boss: q.boss.state, z: q.player.z, ctl: G.g.player.controllable, clean: T.clean(), attack: T.log('player:attack').length }; });
  s.ok('the short one after a retry: any button skips it', r.a === 'intro' && r.b === 'fight' && r.boss === 'pressure' && r.ctl && r.clean === '800,true,5,2100,1,0', `z ${fmt(r.z)}, ${r.clean}`);
  const jump = await s.run(() => { let far = 0; for (const at of [24, 36, 60, 90]) { G.kill('player'); T.to('retry_prompt', 12); G.sim(40); G.press('retry'); G.sim(at); const a = G.state(); G.press('any'); G.sim(1); const b = G.state(); if (a.flow === 'intro') far = Math.max(far, Math.hypot(a.player.x - b.player.x, a.player.z - b.player.z)); } return far; });
  s.ok('... and the knight stays where he is', jump < .1, `${fmt(jump)} m in one picture`);
}
s.section('the second look is made while the title stands');
{
  const r = await s.run(() => { const o = {}, F = G.g.flow; F.title(); G.sim(80); F.looks.delete('retro'); G.clearLog(); for (let i = 0; i < 3; i++) { G.press('style'); G.sim(5); } o.waits = T.log('style:wait').length; o.still = G.state().style; F.lookReady('retro'); G.sim(1); o.then = G.state().style; o.swaps = T.log('style').length; G.press('style'); G.sim(1); o.back = G.state().style; return o; });
  s.ok('F1 before it is ready waits, once, and follows by itself', r.waits === 1 && r.still === 'souls' && r.then === 'retro' && r.swaps === 1 && r.back === 'souls', r);
}
s.section('downloads');
{
  // src/core/net.ts knows every file of a start, otherwise the bar lies and the file comes late
  const r = await p.evaluate(async () => {
    const { items } = await import('/src/core/net.ts'), asked = performance.getEntriesByType('resource').map(e => new URL(e.name)).filter(u => u.pathname.includes('/assets/') && !u.pathname.includes('/assets/ui/')).map(u => u.pathname.split('/assets/')[1]), n = {}; for (const a of asked) n[a] = (n[a] ?? 0) + 1;
    return { files: items.length, unknown: [...new Set(asked)].filter(a => !items.some(i => i.path === a)), lost: items.filter(i => i.lost).map(i => i.path), idle: items.filter(i => !i.used).map(i => i.path), twice: Object.entries(n).filter(x => x[1] > 1).map(x => x[0]) }; });
  s.ok('every file is in the list of src/core/net.ts', r.unknown.length === 0, r.unknown.join(', ')); s.ok('every file of the list exists', r.lost.length === 0, r.lost.join(', ')); s.ok('... and is used', r.idle.length === 0, r.idle.join(', ')); s.ok('nothing is asked for twice', r.twice.length === 0, r.twice.join(', '));
  // sizes far from the truth make the bar run at an uneven pace
  const root = new URL('../../', import.meta.url), table = new Function('return ' + fs.readFileSync(new URL('src/core/net.ts', root), 'utf8').match(/const FILES[^=]*= (\{[\s\S]*?\n\});/)[1])(); let off = 0, all = 0; const wrong = [];
  for (const [dir, files] of Object.entries(table)) for (const [name, kB] of Object.entries(files)) { const f = new URL(`public/assets/${dir}/${name}`, root); if (!fs.existsSync(f)) continue; const real = Math.round(fs.statSync(f).size / 1000), d = Math.abs(real - kB); all += real; off += d; if (d > Math.max(4, real * .05)) wrong.push(`${dir}/${name}: ${real} instead of ${kB}`); }
  s.ok('the sizes in that list are right to one part in a hundred', off < all * .01, `${off} of ${all} kB off${wrong.length ? '. Put in: ' + wrong.join(', ') : ''}`);
}
s.section('a battle that ends in the middle of everything restarts clean');
{
  const r = await s.run(() => { G.g.flow.fightNow(); G.sim(2); const bad = []; const cases = { circlets: () => { G.bossAttack('circlet'); G.sim(110); }, wave: () => { G.bossAttack('mace_heavy'); G.until('s.shockwaves.length > 0', 8); }, light: () => { G.bossAttack('mace_light'); G.sim(200); }, drinking: () => { G.set({ hp: 200 }); G.press('potion'); G.sim(20); }, blocking: () => { G.input({ block: true }); G.sim(20); }, attacking: () => { G.press('heavy'); G.sim(30); }, locked: () => { G.press('lock'); G.sim(20); }, retro: () => { G.press('style'); G.sim(2); } };
    for (const [k, f] of Object.entries(cases)) for (const who of ['player', 'boss']) { f(); G.input(null); G.kill(who); G.input({}); T.to('retry_prompt', 14); G.sim(40); G.press('retry'); G.sim(2); G.input(null); if (T.to('fight', 20) < 0) bad.push(k + ' ' + who + ': no fight'); const c = T.clean(), q = G.state(); if (c !== '800,true,5,2100,1,0' || q.cam.mode !== 'orbit' || !/idle|move/.test(q.player.state) || q.player.upperClip || q.boss.state !== 'pressure') bad.push([k, who, c, q.cam.mode, q.player.state, q.player.upperClip, q.boss.state].join(' ')); } if (G.state().style !== 'souls') { G.press('style'); G.sim(1); } return bad; });
  s.ok('16 endings, 16 clean starts', r.length === 0, r.slice(0, 3).join(' | '));
}
s.section('no leaks');
{
  const r = await s.run(async () => { const snap = () => { const m = G.w.renderer.info.memory; let n = 0; G.w.scene.traverse(() => n++); let l = 0; for (const h of G.w.events.map.values()) l += h.size; return [m.geometries, m.textures, n, l]; }; const round = async i => { G.bossAttack(['circlet', 'mace_heavy', 'mace_light'][i % 3]); await G.step(80); G.kill(i % 2 ? 'player' : 'boss'); await G.step(4); T.to('retry_prompt', 14); G.sim(40); G.press('retry'); await G.step(3); T.to('fight', 20); await G.step(3); };
    for (let i = 0; i < 4; i++) await round(i); const a = snap(), h0 = performance.memory?.usedJSHeapSize; for (let i = 0; i < 20; i++) await round(i); const b = snap(), h1 = performance.memory?.usedJSHeapSize; return { a, b, heap: (h1 - h0) / 1e6, n: G.g.flow.battles }; });
  s.ok('20 more battles: same number of geometries, textures, objects, listeners', r.b.every((x, i) => x <= r.a[i]), `${r.a} > ${r.b}`); s.ok('and no growing heap', r.heap < 40, `${r.heap.toFixed(1)} MB (not collected), ${r.n} battles in this session`);
}
s.section('pause');
{
  const r = await s.run(() => { const o = {}; T.fresh({ passive: false, player: [0, -3, 0], boss: [0, 1, 180], seed: 4 }); G.bossAttack('mace_light'); G.input({ move: [1, 0] }); G.sim(50); const a = JSON.stringify([G.state().player, G.state().boss, G.state().cam]); G.press('pause'); G.sim(1); o.on = G.state().paused; G.input({ move: [1, 0], look: [1, 1] }); G.press('light'); G.press('any'); G.sim(120); o.same = JSON.stringify([G.state().player, G.state().boss, G.state().cam]) === a; o.style = T.style(); o.still = G.state().paused; G.input({ move: [1, 0] }); G.press('confirm'); G.sim(1); o.off = !G.state().paused; G.sim(30); o.runs = JSON.stringify(G.state().player) !== JSON.stringify(JSON.parse(a)[0]); o.noAttack = T.log('player:attack').length; o.ev = T.log('pause').map(e => e.on).join(); G.input(null);
    G.press('pause'); G.sim(1); G.sim(6); G.press('pause'); G.sim(1); o.guard = G.state().paused; G.sim(15); G.press('pause'); G.sim(1); o.esc = !G.state().paused;
    G.press('pause'); G.sim(1); G.w.events.emit('ui:command', { cmd: 'resume' }); o.cmd = !G.state().paused; G.press('pause'); G.sim(1); G.w.events.emit('ui:command', { cmd: 'retry' }); G.sim(1); o.retry = [G.state().paused, G.state().flow]; return o; });
  s.ok('everything stands still, to the last digit', r.on && r.same && r.still); s.ok('the style can still be changed', r.style); s.ok('a confirming button goes on, nothing pressed meanwhile happens', r.off && r.runs && r.noAttack === 0 && r.ev === 'true,false', r.ev); s.ok('the key that opened it closes it, but not at once', r.guard && r.esc); s.ok('the buttons of the pause panel work', r.cmd && !r.retry[0] && r.retry[1] === 'intro', r.retry.join());
}
await s.end();
