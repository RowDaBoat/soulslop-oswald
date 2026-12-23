// The camera: orbit only turns on input, target mode is one straight line, the distance is the same everywhere, hand-overs are smooth, both fighters stay in the
// picture and the room never stands in front of them.
import { start } from './lib.mjs';
// it starts in the retro look: that one takes the projection of the camera as it finds it
const s = await start('camera', { width: 1280, height: 720, query: '&style=retro' });
const C = await s.run(() => G.CFG.camera);
await s.run(async () => {
  const V = () => G.g.player.pos.clone(), { Raycaster } = await import('/@id/three/webgpu');
  /** angle in degrees between camera>knight and camera>target seen from above */
  T.bend = () => { const c = G.w.camera.position, p = G.g.cam.pivotPoint, t = G.g.cam.focus, a = Math.atan2(p.x - c.x, p.z - c.z), b = Math.atan2(t.x - c.x, t.z - c.z); return Math.abs(T.wrap(a - b)) / T.deg; };
  T.dir = () => { const e = G.w.camera.matrixWorld.elements; return [-e[8], -e[9], -e[10]]; };
  T.angle = (a, b) => Math.acos(Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2])) / T.deg;
  /** metres from the lens to the point it turns around, seen from above */
  T.away = () => { const c = G.w.camera.position, p = G.g.cam.pivotPoint; return Math.hypot(c.x - p.x, c.z - p.z); };
  /** camera travel frame by frame: turn (deg) and move (m) */
  T.film = (n, each) => { let d0 = T.dir(), p0 = G.w.camera.position.clone(); const o = []; for (let i = 0; i < n; i++) { each?.(i); G.sim(1); const d1 = T.dir(), p1 = G.w.camera.position.clone(); o.push({ turn: T.angle(d0, d1), move: p1.distanceTo(p0), y: p1.y }); d0 = d1; p0 = p1; } return o; };
  T.at = (ch, bone, up = 0) => { const v = V(); ch.worldPos(bone, v); v.y += up; return v; };
  T.ndc = (ch, bone, up = 0) => T.at(ch, bone, up).project(G.w.camera);
  T.out = q => Math.abs(q.x) > 1 || Math.abs(q.y) > 1 || q.z > 1;
  T.random = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  // the room: rules and camera run without it, `room` makes it look at the lens
  const f = { dt: 1 / 60, realDt: 1 / 60, time: 0, frame: 0 }, ray = new Raycaster(); stone = []; T.sides = [];
  G.w.arena.group.traverse(o => { if (/^Side_/.test(o.name)) T.sides.push(o); if (o.isMesh && !/_floor|^dark$/.test(o.name)) stone.push([o, (o.geometry.boundingSphere ?? (o.geometry.computeBoundingSphere(), o.geometry.boundingSphere)).clone().applyMatrix4(o.matrixWorld)]); });
  const drawn = o => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
  T.room = () => G.w.arena.update(f);
  /** what of the room stands between the lens and this place */
  T.hidden = p => { const c = G.w.camera.position; ray.set(c, p.clone().sub(c).normalize()); ray.far = p.distanceTo(c); const h = ray.intersectObjects(stone.filter(([o, ball]) => ball.distanceToPoint(c) < ray.far && drawn(o)).map(x => x[0]), false); return h.length ? h[0].object.name : ''; };
});

s.section('orbit mode');
{
  const lens = await s.run(() => { const c = G.w.camera; return { style: G.w.style, z: c.projectionMatrix.elements[10], want: c.far / (c.near - c.far) }; });
  s.ok('its projection has the depth range of WebGPU from the first picture on, otherwise every effect reads half the distances', lens.style === 'retro' && Math.abs(lens.z - lens.want) < 1e-6, lens);
  const r = await s.run(() => { T.fresh({ hold: true, player: [0, -3, 0] }); const y0 = G.state().cam.yaw, t0 = G.state().cam.tilt; let turn = 0;
    // run, attack, block, drink for ten seconds without touching the camera
    for (let i = 0; i < 600; i++) { const a = i * .02; G.input({ move: [Math.sin(a), Math.cos(a * .7)], block: i % 200 > 150 }); if (i % 97 === 0) G.press('light'); if (i === 300) G.press('potion'); const c = G.sim(1).cam; turn = Math.max(turn, Math.abs(T.wrap(c.yaw - y0)), Math.abs(c.tilt - t0)); }
    const o = { turn: turn / T.deg }; T.fresh({ hold: true, player: [0, 0, 0] }); const a = G.state().cam; G.input({ look: [.5, 0] }); G.sim(1); const b = G.state().cam; G.input({ look: [0, .2] }); G.sim(1); const c = G.state().cam; o.dx = T.wrap(b.yaw - a.yaw); o.dy = c.tilt - b.tilt;
    G.input({ look: [0, 9] }); G.sim(3); o.down = G.state().cam.tilt; G.input({ look: [0, -9] }); G.sim(3); o.up = G.state().cam.tilt; o.floor = G.state().cam.y; G.sim(2); return o; });
  s.near('ten seconds of running and fighting turn it by (deg)', r.turn, 0, .001); s.near('mouse to the right turns it to the right by exactly that much', r.dx, -.5, 1e-6); s.near('mouse down tilts it down', r.dy, -.2, 1e-6);
  s.near('looks down at most', -r.down, C.pitchMax, .001); s.ok('looks up without diving into the floor', r.up > .1 && r.floor > .25, `tilt ${r.up.toFixed(2)}, height ${r.floor.toFixed(2)} m`);
}
s.section('fixed distance, also with a wall in his back');
{
  // a full turn at every wall and in every corner, then backwards into the walls
  const r = await s.run(() => { const o = { lo: 9, hi: 0, jump: 0, run: 0 };
    for (const [x, z] of [[0, 0], [9.9, 0], [-9.9, 4], [0, -11.9], [0, 11.9], [7.6, 11.2], [-8.6, -10.2], [9.2, 9.6]]) { T.fresh({ hold: true, player: [x, z, 0], boss: [0, 0, 0] }); G.sim(30); let d0 = null;
      for (let i = 0; i < 240; i++) { G.input({ look: [.03, 0] }); const c = G.sim(1).cam, d = Math.hypot(T.away(), c.y - G.CFG.camera.height); o.lo = Math.min(o.lo, d); o.hi = Math.max(o.hi, d); if (d0) o.jump = Math.max(o.jump, G.w.camera.position.distanceTo(d0)); d0 = G.w.camera.position.clone(); } }
    for (let k = 0; k < 12; k++) { G.teleport({ player: [0, 0, k * 30], boss: [0, -11, 0] }); G.view(k * 30 + 180); G.input({ move: [0, -1] }); G.sim(20); o.run = Math.max(o.run, ...T.film(200).map(x => x.move)); } return o; });
  s.ok('a full turn at eight places', Math.abs(r.lo - C.distance) < .01 && Math.abs(r.hi - C.distance) < .01, `${r.lo.toFixed(3)} to ${r.hi.toFixed(3)} m`); s.ok('no pop on the way', r.jump < C.distance * .031, `${r.jump.toFixed(3)} m per frame, that is the turn itself`);
  s.ok('nor when he runs backwards into the walls', r.run < .1, `${r.run.toFixed(3)} m per frame, he runs ${(4.6 / 60).toFixed(3)}`);
}
s.section('target mode: camera, knight and target on one line');
{
  const r = await s.run(() => { T.fresh({ player: [0, -3, 0], boss: [0, 2, 180] }); G.press('lock'); G.sim(75); let bend = 0, lo = 9, hi = 0, real = 0; const o = { mode: G.state().cam.mode, target: G.state().cam.target, events: T.log('lock').length };
    for (let i = 0; i < 900; i++) { G.input({ move: [Math.sin(i * .013), Math.cos(i * .021) * .8] }); const c = G.sim(1).cam; bend = Math.max(bend, T.bend()); const p = G.g.player.pos, t = G.g.cam.focus; real = Math.max(real, Math.abs(T.wrap(Math.atan2(p.x - c.x, p.z - c.z) - Math.atan2(t.x - c.x, t.z - c.z))) / T.deg); const d = Math.hypot(c.x - p.x, c.z - p.z); lo = Math.min(lo, d); hi = Math.max(hi, d); }
    return { ...o, bend, real, lo, hi }; });
  s.ok('locks on', r.mode === 'target' && r.target === 'chest' && r.events === 1, r.target); s.ok('camera, knight, target: one line', r.bend < .02, `worst bend ${r.bend.toFixed(4)} deg, against his moving body ${r.real.toFixed(2)} deg`);
  s.ok('15 s of strafing round a walking Oswald keep the distance', r.hi - r.lo < .5, `${r.lo.toFixed(2)} to ${r.hi.toFixed(2)} m`);
}
s.section('hand-overs');
{
  const r = await s.run(() => { const o = {}; const peak = f => Math.max(...f.map(x => x.turn)), jerk = f => Math.max(...f.slice(1).map((x, i) => Math.abs(x.turn - f[i].turn)));
    const sum = (name, f) => { o[name] = { peak: peak(f), jerk: jerk(f), first: f[0].turn, total: f.reduce((a, x) => a + x.turn, 0), move: Math.max(...f.map(x => x.move)), settle: f.findLastIndex(x => x.turn > .05) / 60 }; };
    T.fresh({ hold: true, player: [0, -3, 0], boss: [0, 1, 180] }); G.view(35); G.sim(3); G.press('lock'); sum('lock, 35 deg off', T.film(90));
    for (const n of ['to the helm', 'to the hips', 'to the chest']) { G.press('switch'); sum('switch ' + n, T.film(75)); }
    G.press('switch', 0, 1); T.film(60); o.up = G.state().cam.target; G.press('switch', 0, -1); T.film(60); o.down = G.state().cam.target; G.press('switch', 0, -1); T.film(60); o.down2 = G.state().cam.target;
    // switching again in the middle of a switch
    G.press('switch'); const a = T.film(8); G.press('switch'); const b = T.film(60); sum('switch during a switch', a.concat(b));
    G.press('lock'); sum('back to orbit', T.film(75)); o.mode = G.state().cam.mode;
    // the same lock at other frame rates
    const at = fps => { T.fresh({ hold: true, player: [0, -3, 0], boss: [0, 1, 180] }); G.view(35); G.sim(3); G.press('lock'); G.sim(Math.round(fps * .3), 1 / fps); return G.state().cam.yaw / T.deg; }; o.rate = [30, 60, 120].map(at); return o; });
  for (const [k, v] of Object.entries(r)) if (v.peak !== undefined) s.ok(k, v.jerk < .75 && v.first < 1 && v.settle < 1.3, `turns ${v.total.toFixed(1)} deg, fastest ${(v.peak * 60).toFixed(0)} deg/s, biggest change of speed ${(v.jerk * 60).toFixed(0)} deg/s per frame, done after ${v.settle.toFixed(2)} s`);
  s.ok('switching really moves the picture', r['switch to the helm'].total > 2 && r['switch to the hips'].total > 2);
  s.ok('the stick picks the target in its direction', r.up === 'head' && r.down === 'chest' && r.down2 === 'hips', `up ${r.up}, down ${r.down}, down ${r.down2}`); s.ok('pressing again goes back to orbit', r.mode === 'orbit');
  s.ok('30, 60 or 120 pictures a second: the same way', Math.max(...r.rate) - Math.min(...r.rate) < .5, r.rate.map(x => x.toFixed(2)).join(' '));
}
s.section('whom the lock finds');
{
  const r = await s.run(() => { T.fresh({ hold: true, player: [0, 0, 90], boss: [0, 7, 180] }); G.view(180); G.sim(2); G.press('lock'); T.film(60); const c = G.state(), o = { mode: c.cam.mode, off: Math.abs(T.wrap(c.cam.yaw - c.player.yaw)) / T.deg, locks: T.log('lock').length, miss: [] };
    // with a wall in his back, close to the giant, looking at the floor or up into the vault: he is there, so he is found
    for (const [x, z, bx, bz] of [[10, 0, 7.6, 0], [-10, 4, -7.4, 4], [0, -11.8, 0, -9.2], [3, 11.8, 3, 9.4], [8.2, 10.6, 6.4, 8.8], [-8.2, -10.6, -6.4, -8.8], [0, 0, 0, 1.9], [0, -11, 0, 11]]) for (const pitch of [-20, 9, 35, 60]) { const a = Math.atan2(bx - x, bz - z) / T.deg; T.fresh({ hold: true, player: [x, z, a], boss: [bx, bz, a + 180] }); G.view(a + 20, pitch); G.sim(2); G.press('lock'); G.sim(2); if (G.state().cam.mode !== 'target') o.miss.push(`${x},${z} at ${pitch}`); }
    return o; });
  s.ok('Shift with Oswald behind the camera does not lock, it looks where the knight looks', r.mode === 'orbit' && r.off < .1 && r.locks === 0, r); s.ok('Oswald before him is found at every wall and with every tilt', r.miss.length === 0, r.miss.join(' | '));
}
s.section('both fighters in the picture, nothing before them');
{
  const r = await s.run(() => { const rnd = T.random(5), v = G.g.player.pos.clone(), miss = { helm: 0, head: 0, hips: 0, boots: 0 }, bad = [], wall = []; let n = 0, open = 0; T.fresh({ hold: true });
    while (n < 260) { const px = (rnd() - .5) * 20, pz = (rnd() - .5) * 24, a = rnd() * 6.283, d = 1.5 + rnd() * rnd() * 11, bx = px + Math.sin(a) * d, bz = pz + Math.cos(a) * d; v.set(px, 0, pz); if (G.w.arena.collide(v, .42)) continue; v.set(bx, 0, bz); if (G.w.arena.collide(v, .95)) continue;
      G.teleport({ player: [px, pz, a / T.deg], boss: [bx, bz, a / T.deg + 180] }); G.view(a / T.deg); if (G.state().cam.mode !== 'target') G.g.cam.lockOn(G.g.boss.targets[n % 3]); G.sim(50); T.room(); n++; const K = G.g.player.character, B = G.g.boss.character, here = `${px.toFixed(1)}/${pz.toFixed(1)}/${d.toFixed(1)}`;
      for (const [k, q] of [['helm', T.ndc(B, 'head', .3)], ['head', T.ndc(K, 'head', .1)], ['hips', T.ndc(K, 'pelvis')], ['boots', T.ndc(K, 'foot_l')]]) if (T.out(q) || (k !== 'helm' && q.y < -.8)) { miss[k]++; bad.push(`${k} ${here}`); }
      if (T.sides.some(x => !x.visible)) { open++; if (open % 3 === 0) for (const [c, b, u] of [[K, 'head', .1], [K, 'foot_l', .1], [B, 'spine_03', 0], [B, 'head', .3]]) { const w = T.hidden(T.at(c, b, u)); if (w) wall.push(`${w} ${here}`); } } }
    return { n, miss, open, bad: bad.slice(0, 6), wall }; });
  s.ok(`${r.n} random places: Oswald's helm, the knight's head, hips and boots are always in the picture and above the boss bar`, Object.values(r.miss).every(x => !x), `${JSON.stringify(r.miss)} ${r.bad.join(' ')}`);
  s.ok(`the lens was outside in ${r.open} of them: no part of the room before the two`, r.open > 60 && r.wall.length === 0, r.wall.slice(0, 5).join(' | '));
}
{
  // the free view along the walls and in the corners, from the floor up to steeply down: the room hides neither him nor a corner of the picture
  const r = await s.run(() => { const rnd = T.random(9), v = G.g.player.pos.clone(), bad = []; let n = 0, open = 0; T.fresh({ hold: true, player: [0, 0, 0], boss: [0, 5, 180] });
    while (n < 220) { const px = (rnd() - .5) * 21.6, pz = (rnd() - .5) * 25.4; if (Math.abs(px) < 8.4 && Math.abs(pz) < 10.6 && Math.abs(px) + Math.abs(pz) < 17) continue; v.set(px, 0, pz); if (G.w.arena.collide(v, .42)) continue; const a = rnd() * 360, pitch = n % 2 ? 36 + rnd() * 24 : rnd() * 56 - 20; n++;
      G.teleport({ player: [px, pz, a], boss: [-px / 2, -pz / 2, 0] }); G.view(a, pitch); G.sim(2); for (let i = 0; i < 24; i++) T.room(); if (T.sides.some(x => !x.visible)) open++; const K = G.g.player.character, cam = G.w.camera, before = (x, y) => T.hidden(v.set(x, y, .5).unproject(cam).sub(cam.position).setLength(1.3).add(cam.position).clone());
      const w = T.hidden(T.at(K, 'head', .1)) || T.hidden(T.at(K, 'foot_l', .1)) || before(-.8, .8) || before(.8, .8) || before(0, .8) || before(-.8, 0) || before(.8, 0) || before(-.8, -.7) || before(.8, -.7); if (w) bad.push(`${w} ${px.toFixed(1)}/${pz.toFixed(1)} yaw ${a.toFixed(0)} pitch ${pitch.toFixed(0)}`); }
    return { n, open, bad }; });
  s.ok(`${r.n} free views at the walls, ${r.open} from outside: nothing of the room before him or before the lens`, r.open > 80 && r.bad.length === 0, r.bad.slice(0, 5).join(' | '));
}
{
  const r = await s.run(() => { const o = [], w = { base: G.g.player.pos.clone(), tip: G.g.player.pos.clone() };
    for (const a of ['mace_light', 'mace_heavy', 'roar']) for (const d of [1.6, 2.4, 3.4, 5]) { T.fresh({ hold: true, player: [0, -2.5, 0], boss: [0, -2.5 + d, 180], hp: 800 }); G.g.cam.lockOn(G.g.boss.targets[0]); G.sim(60); G.clearLog(); G.bossFrozen(false); if (a === 'roar') { G.passive(true); G.g.boss.turning = true; } else G.bossAttack(a); let top = -9, boots = 9, wide = 0;
      for (let i = 0; i < 200; i++) { const c = G.sim(1).cam; if (T.log('boss:impact').length) break; G.g.boss.character.weapon(w); top = Math.max(top, w.tip.project(G.w.camera).y); boots = Math.min(boots, T.ndc(G.g.player.character, 'foot_l').y); wide = Math.max(wide, c.fov); } o.push({ a, d, top, boots, wide }); } return o; });
  s.ok('the raised mace is in the picture until it lands, and so are the boots', r.every(x => x.top < .97 && x.boots > -.95 && x.wide < C.fov + 5), r.map(x => `${x.a} ${x.d} m ${x.top.toFixed(2)} ${x.boots.toFixed(2)}`).join(', '));
}
s.section('the open side of the room');
{
  const r = await s.run(() => { const A = G.w.arena, o = { wrong: [], deep: 0, pop: 1, grew: 0, seen: 0 }, lamps = A.data.torches.map(t => t.pos), shown = () => T.sides.map(x => x.visible);
    const H = A.data.cameraHull;
    // out through every wall and corner and back at a run: a side is black before it goes, and stays black as long as it is away
    for (let k = 0; k < H.length; k++) { const a = H[k], b = H[(k + 1) % H.length], mx = (a[0] + b[0]) / 2, mz = (a[1] + b[1]) / 2, l = Math.hypot(mx, mz), c = G.w.camera.position; let was = shown(), dark = lamps.map(p => A.darkAt(p[0], p[2])); c.set(mx * .4, 2.35, mz * .4); G.g.cam.mode = 'orbit'; T.room(); was = shown(); dark = lamps.map(p => A.darkAt(p[0], p[2]));
      for (let i = 0; i < 320; i++) { const s = l * .4 + Math.min(i, 320 - i) * 5.5 / 60; c.set(mx / l * s, 2.35, mz / l * s); T.room(); const now = shown(), d = lamps.map(p => A.darkAt(p[0], p[2]));
        d.forEach((x, j) => { o.deep = Math.max(o.deep, x); if (x === 1 && dark[j] < 1) o.pop = Math.min(o.pop, dark[j]); o.grew = Math.max(o.grew, Math.abs(x - dark[j])); if (A.isCut(lamps[j][0], lamps[j][2]) !== x > .5) o.wrong.push('isCut'); }); o.seen = Math.max(o.seen, now.filter(x => !x).length); was = now; dark = d; } if (shown().includes(false)) o.wrong.push(`side ${k} did not come back`); }
    return o; });
  s.ok('a side falls into the dark before it goes, and comes back', r.wrong.length === 0 && r.deep === 1 && r.pop > .95 && r.grew < .2, `dark ${r.pop.toFixed(2)} in the picture before it goes, ${r.grew.toFixed(2)} per picture at most, up to ${r.seen} sides away ${r.wrong.slice(0, 4).join(' ')}`);
}
s.section('the entrance');
{
  // told in full, skipped at six moments, and the short one of a retry. The view never swings to the vault, never loses the knight and arrives without a jump
  const r = await s.run(() => { const o = [], F = G.g.flow; const lamps = G.w.arena.data.torches.map(t => t.pos); let whole = true;
    for (const at of [null, .8, 2.4, 3.2, 4.6, 5.6, 7.2, 'retry']) { G.bot(null); G.input(null); F.long = at !== 'retry'; F.begin(); let i = 0; const staged = () => { G.sim(1); T.room(); if (G.g.cam.mode === 'cinematic' && (T.sides.some(x => !x.visible) || lamps.some(p => G.w.arena.darkAt(p[0], p[2])))) whole = false; };
      if (at === null) while (G.g.cam.mode === 'cinematic' && i++ < 1200) staged(); else if (at !== 'retry') { for (; i < at * 60; i++) staged(); G.press('any'); G.sim(6); G.press('any'); }
      const q = { at: at ?? 'end', up: -90, lost: 0, turn: 0, move: 0, wall: '' }; G.sim(1); let d0 = T.dir(), p0 = G.w.camera.position.clone();
      for (let k = 0; k < 150; k++) { G.sim(1); const d = T.dir(), p = G.w.camera.position.clone(), h = T.ndc(G.g.player.character, 'head'); q.up = Math.max(q.up, Math.asin(d[1]) / T.deg); if (T.out(h)) q.lost++; q.turn = Math.max(q.turn, T.angle(d0, d) * 60); q.move = Math.max(q.move, p.distanceTo(p0) * 60); d0 = d; p0 = p; if (k % 25 === 0) { T.room(); q.wall ||= T.hidden(T.at(G.g.player.character, 'head')); } }
      o.push(q); } return { o, whole }; });
  for (const q of r.o) s.ok(`${q.at === 'end' ? 'seen to the end' : q.at === 'retry' ? 'the short one' : `skipped after ${q.at} s`}: calm, the knight always in view`, q.up < 6 && q.lost === 0 && q.turn < 60 && q.move < 8.5 && !q.wall, `looks up ${q.up.toFixed(0)} deg at most, turns ${q.turn.toFixed(0)} deg/s, moves ${q.move.toFixed(1)} m/s${q.lost ? `, knight lost in ${q.lost} pictures` : ''} ${q.wall}`);
  s.ok('staged shots show the whole room', r.whole);
}
s.section('shake');
{
  const r = await s.run(() => { T.fresh({ hold: true, player: [0, -3, 0], boss: [0, 1, 180] }); G.sim(30); const p0 = G.w.camera.position.clone(), d0 = T.dir(); G.g.cam.shake(.8); let far = 0; for (let i = 0; i < 90; i++) { G.sim(1); far = Math.max(far, G.w.camera.position.distanceTo(p0)); } G.sim(60); return { far, back: G.w.camera.position.distanceTo(p0), turn: T.angle(d0, T.dir()), trauma: G.state().cam.trauma }; });
  const q = await s.run(() => { T.fresh({ hold: true, player: [0, -3, 0], boss: [0, 1, 180] }); G.sim(30); const o = [0, 0, 0]; G.w.events.emit('boss:phase', { phase: 2 }); for (let i = 0; i < 150; i++) { const t = G.sim(1).cam.trauma, k = i < 40 ? 0 : i < 88 ? 1 : i > 115 ? 2 : -1; if (k >= 0) o[k] = Math.max(o[k], t); } return o; });
  s.ok('his roar shakes it for as long as his voice', q[0] === 0 && q[1] > .2 && q[1] < .5 && q[2] === 0, q.map(x => x.toFixed(2)).join(' '));
  s.ok('shakes and comes to rest where it was', r.far > .02 && r.back < .001 && r.trauma === 0 && r.turn < .02, r);
}
s.section('the last blow');
{
  const r = await s.run(() => { const o = {}, go = (who, lock) => { T.fresh({ hold: true, player: [0, -3, 0], boss: [0, -.4, 180] }); if (lock) { G.g.cam.lockOn(G.g.boss.targets[0]); G.sim(60); } const y0 = G.state().cam.yaw; G.kill(who); let fast = 0, lost = 0, y = y0; const K = G.g.player.character, B = G.g.boss.character;
      for (let i = 0; i < 270; i++) { const c = G.sim(1).cam; if (i > 1) fast = Math.max(fast, Math.abs(T.wrap(c.yaw - y)) / T.deg * 60); y = c.yaw; if (T.out(T.ndc(K, 'pelvis')) || T.out(T.ndc(B, 'pelvis'))) lost++; }
      const c = G.state().cam; return { mode: c.mode, turn: Math.abs(T.wrap(c.yaw - y0)) / T.deg, fast, lost, dist: T.away(), hips: T.ndc(K, 'pelvis').y, helm: T.ndc(B, 'head', .3).y }; };
    o.boss = go('boss', true); o.last = T.log('lock').at(-1).target; o.free = go('boss', false); o.knight = go('player', true); o.knightFree = go('player', false);
    // killed from afar by a ring; Oswald behind the camera; and a victor who walks away
    T.fresh({ hold: true, player: [0, -6, 0], boss: [0, 5, 180] }); G.g.cam.lockOn(G.g.boss.targets[0]); G.sim(60); G.kill('player'); G.sim(270); o.afar = { hips: T.ndc(G.g.player.character, 'pelvis'), helm: T.ndc(G.g.boss.character, 'head', .3) };
    T.fresh({ hold: true, player: [0, -3, 0], boss: [0, 1, 180] }); G.view(180); G.sim(2); const y1 = G.state().cam.yaw; G.kill('player'); G.sim(270); o.behind = { turn: Math.abs(T.wrap(G.state().cam.yaw - y1)) / T.deg, hips: T.ndc(G.g.player.character, 'pelvis').y };
    T.fresh({ hold: true, player: [0, -3, 0], boss: [0, -.4, 180] }); G.g.cam.lockOn(G.g.boss.targets[0]); G.sim(60); G.kill('boss'); G.input({ move: [-1, -.3] }); G.sim(150); const y2 = G.state().cam.yaw; G.sim(120); o.walk = Math.abs(T.wrap(G.state().cam.yaw - y2)) / T.deg;
    // one touch of the mouse in the middle of the drift, and the camera is his again
    T.fresh({ hold: true, player: [0, -3, 0], boss: [0, -.4, 180] }); G.g.cam.lockOn(G.g.boss.targets[0]); G.sim(60); G.kill('boss'); G.sim(110); const a = G.state().cam.yaw; G.input({ look: [.2, 0] }); G.sim(1); o.take = T.wrap(G.state().cam.yaw - a); G.sim(60); const b = G.state().cam.yaw; G.sim(120); o.still = Math.abs(T.wrap(G.state().cam.yaw - b)) / T.deg; return o; });
  s.ok('the lock ends with Oswald', r.boss.mode === 'orbit' && r.last === null, r.boss.mode); s.ok('the view drifts slowly to the side and keeps both', r.boss.turn > 20 && r.boss.turn < 25 && r.boss.fast < 20 && r.boss.lost === 0, `${r.boss.turn.toFixed(1)} deg, ${r.boss.fast.toFixed(0)} deg/s at most`);
  s.ok('a free camera stays where the player left it', r.free.turn < .001, r.free.turn); s.ok('mouse or stick takes over at once, then nothing moves by itself', Math.abs(r.take + .2) < .02 && r.still < .05, `${r.take.toFixed(3)} for -0.2, afterwards ${r.still.toFixed(3)} deg`);
  s.ok('a victor who walks away has his free camera', r.walk < .05, `${r.walk.toFixed(3)} deg`); s.ok('killed from afar: the body in front, Oswald in the distance', !(Math.abs(r.afar.helm.x) > .6) && r.afar.helm.y > .1 && r.afar.hips.y < -.2 && r.afar.hips.y > -.75, `knight ${r.afar.hips.y.toFixed(2)}, helm ${r.afar.helm.x.toFixed(2)} ${r.afar.helm.y.toFixed(2)}`);
  s.ok('it does not turn round for an Oswald who stood behind it', r.behind.turn < .01 && r.behind.hips < -.2 && r.behind.hips > -.75, `${r.behind.turn.toFixed(3)} deg, knight ${r.behind.hips.toFixed(2)}`);
  for (const [n, q] of [['locked', r.knight], ['free', r.knightFree]]) s.ok(`the fallen knight lies in the picture, Oswald stands over him (${n})`, q.lost === 0 && q.hips > -.75 && q.hips < -.2 && q.helm > .2 && q.helm < .95 && q.fast < 40, `knight ${q.hips.toFixed(2)}, helm ${q.helm.toFixed(2)}, ${q.fast.toFixed(0)} deg/s at most`);
}
await s.end();
