"""anim <command> <knight|oswald> [clip ...] [options]            Manual: tools/anim/README.md

  look    who clip          contact sheet + arcs and curves + all checks, the usual command
  sheet   who clip          contact sheet only
  arcs    who clip          weapon path from front, side, top + speed curves
  strobe  who clip          every weapon position of the swing in one picture
  check   who [clip ...]    checks only, all clips when none is given
  engine  who clip          contact sheet rendered by the game itself with the real character
  game    who clip [...]    the clip in the running fight, through the player's camera, with crossfade and effects
  movie   who clip          mp4 for a person to watch
  build   who               publish to public/assets/anims (only changed clips are solved)
  verify  who [clip ...]    play the published file and compare it with the clip files
  pose    who clip frame    the pose at a frame as a dictionary, to start a follow-up clip from
  lib     [who] [words]     list library clips, with a clip name: show it on our rig
  test                      does the tool still do what the manual says? After a change of the tool, the rig, the armour or a weapon

  --frames 12 | 0,8,14-22/2,hit_on,hit_off+3     --views q,side,top,game,front,back,ql,low,bq     --size 260x300
  --zoom hand_l | hand_r:.35    follow one bone (:metres shown), to look at fingers and grips
  --cols 6    --out file.png    --light dungeon|studio    --style retro    --settle 5    --slow 2    --range 10-40    --dist 2.6    --force
"""
import os, sys, time, json, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from curves import Mistake

def size(o, default):
    """--size 260x300, or --size 260"""
    v = str(o.get('size', default)); w, _, h = v.partition('x'); return int(w), int(h or round(int(w) * 1.15))

def columns(n, o):
    """pictures per row: as asked for, else whatever leaves no gaps"""
    return min(int(o['cols']), n) if 'cols' in o else n if n <= 6 else min((6, 5, 4, 7, 8), key=lambda c: -n % c)
def zoom_of(o):
    """--zoom hand_l or hand_l:.35 -> (bone, metres)"""
    b, _, m = str(o.get('zoom') or '').partition(':')
    if not b: return None
    from rig import Rig; import difflib; have = Rig('knight').names
    if b not in have: raise Mistake(f"--zoom: no bone '{b}'. Close: {' '.join(difflib.get_close_matches(b, have, 6, .3)) or 'head hand_r foot_l'}")
    return b, float(m or .4)
def views_of(o, default):
    """--views q,side. The game camera looks at the whole man, so it does not go with --zoom"""
    import draw as G; have = list(G.Cam.DIR) + ['game']; v = o['views'].split(',') if 'views' in o else list(default)
    for x in v:
        if x not in have: raise Mistake(f"--views: no view '{x}', there are {' '.join(have)}")
    if o.get('zoom') and 'game' in v:
        if 'views' in o: print("the view 'game' is left out, it cannot zoom")
        v = [x for x in v if x != 'game'] or ['q']
    return tuple(v)

def main(argv):
    o = {}; a = []; i = 0
    while i < len(argv):
        if argv[i].startswith('--'): k = argv[i][2:]; flag = k in ('force',); o[k] = True if flag else argv[i + 1]; i += 1 if flag else 2
        else: a.append(argv[i]); i += 1
    if not a or a[0] in ('help', '-h'): print(__doc__); return 0
    cmd, a = a[0], a[1:]
    import rig as R, motion as M
    if cmd == 'lib': return lib(a, o)
    if cmd == 'test': import selftest; return selftest.main(a)
    if not a or a[0] not in ('knight', 'oswald'): print(__doc__); return 1
    who, names = a[0], a[1:]
    import draw as G; gap, wgap = (R.skeleton_gap(who), G.weapon_gap(who)) if cmd != '_bake' else ('', ''); char = f'public/assets/characters/{who}.glb'
    if gap: print(f"ERROR  the skeleton in {char} is not the one these clips are made for: {gap}.\n       If the base rig was changed on purpose: run tools/anim/rigdump.py (see its first lines), then  anim build {who} --force", file=sys.stderr)
    if wgap: print(f"ERROR  a weapon in {char} has another size than the clips are made for: {wgap}.\n       If that was agreed: change it in tools/anim/draw.py (STANDIN, HEAD), then  anim build {who} --force", file=sys.stderr)
    if cmd == '_bake':
        import export as E
        for n in names: E.bake(who, n)
        return 0
    if cmd == 'build':
        import export as E; E.publish(who, force='force' in o); return 0
    if cmd == 'verify':
        import export as E; w = E.verify(who, names); return 0 if max(w) < .5 else 1
    if cmd == 'check':
        import checks as K, export as E; bad = 0
        for n in names or E.authored(who):
            try: s, X = K.report(M.build(who, n), facts=bool(names))
            except Exception as e:
                if names: raise
                s, X = f'{who}/{n}: FAILED\n' + explain(e), [(2, 0, '')]
            print(s); bad += any(x[0] == 2 for x in X)
        return 1 if bad or gap or wgap else 0
    if not names: print(f'which clip? Have: {" ".join(M.clips(who))}'); return 1
    if cmd == 'game': return game(who, names, o)
    if cmd == 'pose':
        import pprint; f = names[1] if len(names) > 1 else '0'; pprint.pprint(M.pose_of(who, names[0], f if not f.lstrip('-').replace('.', '').isdigit() else float(f)), sort_dicts=False, width=150); return 0
    import show as V, draw as G; bad = 0
    for n in names:
        t0 = time.time(); c = M.build(who, n); d = V.Data(c); t1 = time.time(); out = lambda kind, ext='png': o.get('out') or os.path.join(outdir(), f'{who}_{n}_{kind}.{ext}')
        W, H = size(o, '260x300'); views = views_of(o, V.VIEWS); say = lambda f: print(f'{f}   ({time.time() - t0:.1f} s, solving {t1 - t0:.1f})')
        if cmd == 'engine': bad = engine(who, n, c, d, o, out('engine')) or bad; continue
        if cmd == 'movie': V.movie(d, out('movie', 'mp4'), views=views_of(o, ('q', 'side', 'game')), slow=int(o.get('slow', 1))); say(out('movie', 'mp4')); continue
        if cmd in ('look', 'sheet'): fr = V.parse_frames(d, o.get('frames')); im = V.sheet(d, fr, views, (W, H), columns(len(fr), o), zoom=zoom_of(o)); f = out('sheet'); G.save_png(f, im); say(f)
        if cmd in ('look', 'arcs'): r = [int(x) for x in o['range'].split('-')] if 'range' in o else (0, None); im = np.concatenate([V.arcs(d, a=r[0], b=r[1]), V.charts(d)], 0); f = out('arcs') if cmd == 'arcs' else os.path.join(outdir(), f'{who}_{n}_arcs.png'); G.save_png(f, im); say(f)
        if cmd == 'strobe': im = V.strobe(d, V.parse_frames(d, o['frames']) if 'frames' in o else None, views_of(o, ('side',))[0], size(o, '1000x640')); f = out('strobe'); G.save_png(f, im); say(f)
        if cmd == 'look': import checks as K; print(K.report(c)[0])
        if cmd not in ('look', 'sheet', 'arcs', 'strobe'): print(__doc__); return 1
    return bad

def outdir():
    from rig import ROOT; d = os.environ.get('ANIM_OUT') or os.path.join(ROOT, 'art/anim/cache/out'); os.makedirs(d, exist_ok=True); return d

def engine(who, name, c, d, o, out):
    import export as E, show as V, draw as G, subprocess, rig as R
    W, H = size(o, '320x380'); fr = V.parse_frames(d, o.get('frames')); views = views_of(o, ('q', 'side', 'game')); cols = columns(len(fr), o); d.ih = c.rig.ix['head']; cells = []
    z = zoom_of(o)
    for v in views:
        ce, s = V.framing(d, fr, v, W, H, pad=1.12) if v != 'game' and not z else (None, 0); row = []
        for i in fr:
            if z: r = c.rig; b = r.ix[z[0]]; at = d.P[i, b] + d.D[i, b] @ (r.Pr[r.ix[z[0].replace('hand', 'middle_01')]] - r.Pr[b]) * .8; fov = 18; eye = at + R.unit(np.array(G.Cam.DIR[v], float)) * (z[1] / 2 / np.tan(np.radians(fov / 2)))
            elif v == 'game': k = V.game_cam(d, i, W, H); eye, at, fov = k.e, k.c, 48
            else: dr = G.Cam.DIR[v]; f = R.unit(np.array(dr, float)); fov = 18; at = ce + d.root[i]; eye = at + f * (s / 2 / np.tan(np.radians(fov / 2)))
            row.append(dict(t=i / 60, eye=[round(float(x), 4) for x in eye], at=[round(float(x), 4) for x in at], fov=fov, label=f'{i}', marks=d.marks(i), flask=bool(d.flask[i]), **({'up': [0, 0, 1]} if v == 'top' else {}), **({'view': v} if not row else {})))
        cells += row + [None] * (-len(row) % cols)
    st = []
    for w in G.WEAPONS[who] + (('flask',) if d.flask.any() else ()):
        so, (v, f, col) = G.STANDIN[w]; t = v[f]; nr = np.repeat(R.unit(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])), 3, 0); st.append(dict(name=w.capitalize(), socket=so, pos=[round(float(x), 4) for x in t.ravel()], nor=[round(float(x), 3) for x in nr.ravel()], col=[float(x) for x in (col.mean(0) ** 2.2)]))
    job = dict(model=o.get('model', f'/assets/characters/{who}.glb'), anims=E.single(who, name), clip=name, light=o.get('light', 'dungeon'), style=o.get('style', 'souls'), settle=int(o.get('settle', 5)), standins=st, floor=o.get('floor', '1') != '0', w=W, h=H, cols=cols, cells=cells, out=os.path.abspath(out), title=f'{who} / {name}   in the engine, {o.get("light", "dungeon")} light')
    j = os.path.join(outdir(), f'{who}_{name}_{os.getpid()}_job.json'); json.dump(job, open(j, 'w')); p = subprocess.run(['node', os.path.join(R.HERE, 'engine.mjs'), j], cwd=R.ROOT, text=True, capture_output=True); os.remove(j); print(p.stdout.strip(), p.stderr.strip()[-1500:]); print(out); return p.returncode

def game(who, names, o):
    """shows the clips as they are now, without publishing them"""
    import export as E, show as V, motion as M, rig as R, subprocess, types
    to = os.path.join(E.CACHE, who, '_try'); E.publish(who, to=to, log=lambda s: None); have = json.load(open(os.path.join(to, who + '.json')))['clips']; W, H = size(o, '420x400'); jobs = []; spec = o.get('frames')
    for n in names:
        if n not in have: print(f'no clip {n}. Have: {" ".join(have)}'); return 1
        m = have[n]; d = V.Data(M.build(who, n)) if n in E.authored(who) else types.SimpleNamespace(N=int(round(m['duration'] * 60)), ev=[(e['t'] * 60, e['n'], {}) for e in m['events']])
        fr = V.parse_frames(d, spec) if n in E.authored(who) or not str(spec or 1).isdigit() else np.linspace(0, d.N, int(spec or 12)).round().astype(int).tolist()
        jobs.append(dict(clip=n, cols=columns(len(fr), o), out=os.path.abspath(o.get('out') or os.path.join(outdir(), f'{who}_{n}_game.jpg')), cells=[dict(t=i / 60, label=str(i), marks=[e for t, e, _ in d.ev if i - .5 <= t < i + .5]) for i in fr]))
    j = os.path.join(outdir(), f'{who}_{os.getpid()}_job.json'); json.dump(dict(who=who, files=os.path.join(to, who), style=o.get('style', 'souls'), w=W, h=H, dist=float(o.get('dist', 2.6 if who == 'knight' else 5.2)), clips=jobs), open(j, 'w'))
    p = subprocess.run(['node', os.path.join(R.HERE, 'ingame.mjs'), j], cwd=R.ROOT, text=True, capture_output=True); os.remove(j); print(p.stdout.strip(), p.stderr.strip()[-1500:]); return p.returncode

def lib(a, o):
    import library as L, show as V, draw as G, motion as M
    who = a.pop(0) if a and a[0] in ('knight', 'oswald') else None; have = L.names()
    hit = [n for n in have if n in a]
    if who and hit:
        ims = []
        for n in hit: x = L.load(who, n); c = M.Clip(who, n); c.frames(x.n - 1); c.use(x); c.solve(); d = V.Data(c); ims.append(V.sheet(d, V.parse_frames(d, o.get('frames', '8')), views_of(o, ('q',)), size(o, '195x230'), int(o.get('cols', 8)), title=f'{n}   {x.n - 1} frames = {(x.n - 1) / 60:.2f} s   {x.way}')); print(f'{n}: {x.n - 1} frames, {x.way}')
        w = max(i.shape[1] for i in ims); f = o.get('out') or os.path.join(outdir(), 'library.png'); G.save_png(f, np.concatenate([np.pad(i, ((0, 0), (0, w - i.shape[1]), (0, 0))) for i in ims], 0)); print(f); return 0
    hit = [n for n in have if not a or any(w in n for w in a)]
    if len(hit) > 40: print('  '.join(hit)); return 0
    for n in hit: x = L.load(who or 'knight', n); print(f'{n:28s}{x.n - 1:4d} frames   {x.way}{"   loop" if x.loop else ""}')
    return 0

def explain(e):
    """what went wrong and in which line of which clip. A stack trace only when the tool itself is to blame"""
    tb = [f for f in traceback.extract_tb(e.__traceback__) if f'{os.sep}art{os.sep}anim{os.sep}' in f.filename]; at = f'  {os.path.relpath(tb[-1].filename)}, line {tb[-1].lineno}:   {tb[-1].line}\n' if tb else ''
    if isinstance(e, SyntaxError): return f'  {os.path.relpath(e.filename)}, line {e.lineno}:   {(e.text or "").strip()}\n  {e.msg}'
    if isinstance(e, Mistake): return at + f'  {e}'
    if at and len(traceback.extract_tb(e.__traceback__)) and tb[-1] == traceback.extract_tb(e.__traceback__)[-1]: return at + f'  {type(e).__name__}: {e}'
    return ''.join(traceback.format_exception(e)) + at.rstrip()

if __name__ == '__main__':
    try: sys.exit(main(sys.argv[1:]))
    except Exception as e: print(explain(e), file=sys.stderr); sys.exit(1)
