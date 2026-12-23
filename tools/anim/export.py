"""Clip files -> public/assets/anims/<who>.glb + .json. Only clips whose sources changed are solved again (art/anim/cache). See README.md"""
import hashlib, json, os, subprocess, sys, time
import numpy as np
import rig as R, motion as M
from rig import ROOT, FPS
CACHE = os.path.join(ROOT, 'art/anim/cache'); STANDIN = os.path.join(ROOT, 'art/anim/placeholder'); OUT = os.path.join(ROOT, 'public/assets/anims')
CLIPS = {'knight': 'idle walk_f walk_b run_f strafe_l strafe_r light_1 light_2 light_3 heavy_1 heavy_2 run_attack block block_hit guard_break parry drink hit_light hit_heavy death'.split(),
         'oswald': 'kneel rise idle walk_f walk_b strafe_l strafe_r turn_l turn_r mace_light mace_heavy circlet stagger roar death'.split()}
TOOLS = [os.path.join(R.HERE, f) for f in ('rig.py', 'curves.py', 'solve.py', 'motion.py', 'library.py')]

def sha(p):
    try: return hashlib.sha1(open(p, 'rb').read()).hexdigest()[:16]
    except FileNotFoundError: return None
def authored(who): return sorted(f[:-3] for f in os.listdir(M.clip_dir(who)) if f.endswith('.py') and not f.startswith('_'))
def baked(who, name): return os.path.join(CACHE, who, name + '.npz')
def fresh(who, name):
    """baked result still matches every file it was made from"""
    f = baked(who, name)
    if not os.path.exists(f): return False
    k = json.loads(str(np.load(f)['meta']))['key']
    if any(p.startswith('art/anim/cache/armour') for p in k): R.armour(who)                    # its armour touches the floor: read the character again if he is newer
    return all(sha(os.path.join(ROOT, p)) == h for p, h in k.items())

FINE = {'pelvis': .015, 'spine_01': .015, 'spine_02': .015, 'spine_03': .015}          # degrees of error a dropped key may cause, default .03, fingers .15
def thin(v, tol, rot):
    """indices of the keys that are needed so that straight lines (slerp for rotations) between them never miss the original by more than tol"""
    n = len(v); keep = [0]; i = 0
    if rot:
        q = R.continuous(v.astype(float)); q /= np.linalg.norm(q, axis=1, keepdims=True); x, y, z, w = q.T; tol = np.radians(tol)
        def err(i, j):
            k = slice(i + 1, j + 1); a, b, c, d = -x[i], -y[i], -z[i], w[i]; X, Y, Z, W = x[k], y[k], z[k], w[k]; r = np.stack([d * X + a * W + b * Z - c * Y, d * Y - a * Z + b * W + c * X, d * Z + a * Y - b * X + c * W], 1); s = np.sqrt((r * r).sum(1)); o = d * W - a * X - b * Y - c * Z; r = r * np.where(s > 1e-9, 2 * np.arctan2(s, o) / np.maximum(s, 1e-12), 2)[:, None]
            return np.sqrt(((r - r[-1] * (np.arange(1, j - i + 1) / (j - i))[:, None]) ** 2).sum(1)).max()
    else:
        p = v.astype(float); err = lambda i, j: np.sqrt(((p[i:j + 1] - p[i] - (p[j] - p[i]) * (np.arange(j - i + 1) / (j - i))[:, None]) ** 2).sum(1)).max()
    while i < n - 1:
        a, step = i + 1, 2                                                  # a is always fine: find the farthest key that still is
        while i + step < n and err(i, i + step) <= tol: a = i + step; step *= 2
        b = min(i + step, n - 1)
        if b > a and b == n - 1 and err(i, b) <= tol: a = b
        while b - a > 1:
            m = (a + b) // 2
            if err(i, m) <= tol: a = m
            else: b = m
        i = a; keep.append(i)
    return np.array(keep)

def bake(who, name):
    """solve one clip and store its local bone curves"""
    c = M.build(who, name); r = c.rig; t, q = r.local(c.D, c.P); deps = sorted({os.path.relpath(p, ROOT) for p in list(c.deps) + TOOLS + [r.path]}); lim = lambda t: float(np.clip(t, 0, c.N)) / FPS
    meta = dict(duration=c.N / FPS, loop=bool(c.loop), speed=float(c.speed), events=[dict(t=round(lim(t), 4), n=n, **({'data': d} if d else {})) for t, n, d in c.ev], key={p: sha(os.path.join(ROOT, p)) for p in deps}); f = baked(who, name); os.makedirs(os.path.dirname(f), exist_ok=True)
    tmp = f + f'.{os.getpid()}.npz'; o = {}
    for b in r.keyed: i = r.ix[b]; k = thin(q[:, i], FINE.get(b, .15 if b.split('_')[0] in R.FINGERS else .03), True); o['r:' + b] = np.column_stack([k, q[k, i]]).astype(np.float32)
    for b in ('root', 'pelvis'): i = r.ix[b]; k = thin(t[:, i], 8e-5, False); o['t:' + b] = np.column_stack([k, t[k, i]]).astype(np.float32)
    np.savez_compressed(tmp, meta=json.dumps(meta), **o); os.replace(tmp, f); return c, meta

def standins(who):
    """clips nobody has written yet: library motion published at the start of the project, {name: (meta, {(node, path): (times, values, interpolation)})}"""
    f = os.path.join(STANDIN, who)
    if not os.path.exists(f + '.glb'):                                      # first run: keep a copy of what is published now
        pub = os.path.join(OUT, who); j = json.load(open(pub + '.json'))
        if not j.get('placeholder'): return {}
        os.makedirs(STANDIN, exist_ok=True); [open(f + e, 'wb').write(open(pub + e, 'rb').read()) for e in ('.glb', '.json')]
    g = R.GLB(f + '.glb'); j = json.load(open(f + '.json')); o = {}
    for a in g.j['animations']:
        tr = {}
        for ch in a['channels']: s = a['samplers'][ch['sampler']]; tr[g.name[ch['target']['node']], ch['target']['path']] = (g.acc(s['input']), g.acc(s['output']), s.get('interpolation', 'LINEAR'))
        o[a['name']] = ({k: v for k, v in j['clips'][a['name']].items()}, tr)
    return o

def tracks(who, name):
    """-> meta, {(bone, path): (times, values, interpolation)}"""
    z = np.load(baked(who, name)); m = json.loads(str(z['meta'])); m.pop('key'); return m, {(k[2:], 'rotation' if k[0] == 'r' else 'translation'): (z[k][:, 0].astype(float) / FPS, z[k][:, 1:], 'LINEAR') for k in z.files if k != 'meta'}

def write_raw(who, clips, path):
    """clips: {name: tracks}. Uncompressed glTF binary: skeleton in its rest pose, a skin without mesh so that loaders know the bones, and the clips"""
    r = R.Rig(who); n = len(r.names); nodes = [dict(name=b, translation=r.Lt[i].tolist(), rotation=r.Lq[i].tolist()) for i, b in enumerate(r.names)]
    for i in range(n):
        p = r.parent[i]
        if p >= 0: nodes[p].setdefault('children', []).append(i)
    nodes.append(dict(name='Rig', children=[0])); blobs, acc = [], []; IB = np.zeros((n, 4, 4), np.float32); IB[:, :3, :3] = r.Rr; IB[:, 3, :3] = -np.einsum('nji,nj->ni', r.Rr, r.Pr); IB[:, 3, 3] = 1          # inverse bind matrices, column-major
    def add(x, typ, **k): blobs.append(x.astype(np.float32)); acc.append(dict(bufferView=len(blobs) - 1, componentType=5126, count=len(x), type=typ, **k)); return len(acc) - 1
    skin = add(IB.reshape(n, 16), 'MAT4'); an = []
    for name, tr in clips.items():
        ch, sa, tm = [], [], {}
        for (b, prop), (t, v, itp) in tr.items():
            v = v if prop == 'translation' else v / np.linalg.norm(v, axis=1, keepdims=True); t = np.asarray(t, np.float32)
            if np.ptp(v, axis=0).max() < 1e-6: t, v, itp = t[[0, -1]], v[[0, -1]], 'LINEAR'
            k = t.tobytes()                                                          # tracks with the same key times share them
            if k not in tm: tm[k] = add(np.asarray(t), 'SCALAR', min=[float(t[0])], max=[float(np.float32(t[-1]))])
            sa.append(dict(input=tm[k], output=add(v, 'VEC3' if prop == 'translation' else 'VEC4'), interpolation=itp)); ch.append(dict(sampler=len(sa) - 1, target=dict(node=r.ix[b], path=prop)))
        an.append(dict(name=name, channels=ch, samplers=sa))
    os.makedirs(os.path.dirname(path), exist_ok=True); R.write_glb(path, dict(asset=dict(version='2.0', generator='tools/anim'), scene=0, scenes=[dict(nodes=[n])], nodes=nodes, skins=[dict(name='Rig', joints=list(range(n)), skeleton=0, inverseBindMatrices=skin)], animations=an, accessors=acc), blobs)

def single(who, name):
    """uncompressed glb with just this clip, for quick looks in the engine. -> path relative to the project"""
    if not fresh(who, name): bake(who, name)
    f = os.path.join(CACHE, who, name + '.glb')
    if not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(baked(who, name)): write_raw(who, {name: tracks(who, name)[1]}, f)
    return os.path.relpath(f, ROOT)

def publish(who, force=False, log=print, to=OUT):
    """bring public/assets/anims (or the folder `to`) up to date"""
    t0 = time.time(); have = authored(who); stale = [n for n in have if force or not fresh(who, n)]; err = []
    if len(stale) > 2:                                                       # three workers, each takes every third clip
        ps = [(g, subprocess.Popen([sys.executable, '-B', os.path.join(R.HERE, 'cli.py'), '_bake', who] + g, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for g in (stale[i::3] for i in range(3)) if g]
        for g, p in ps:
            out = p.communicate()[0]
            if p.returncode: err.append(f'{" ".join(g)}: {out[-1500:]}')
    else:
        for n in stale: bake(who, n)
    if err: raise SystemExit('\n'.join(['some clips failed, nothing was published'] + err))
    t1 = time.time(); std = standins(who); lib, clips, draft = {}, {}, []
    for n in CLIPS[who] + [n for n in have if n not in CLIPS[who]]:
        if n in have: lib[n], clips[n] = tracks(who, n)
        elif n in std: lib[n], clips[n] = std[n]; draft.append(n)
    mine = lambda f: os.path.join(CACHE, who, f'_{os.getpid()}{f}'); raw = mine('_all.glb'); write_raw(who, clips, raw); tmp = mine('_packed.glb')
    p = subprocess.run(['node', os.path.join(R.HERE, 'pack.mjs'), raw, tmp], capture_output=True, text=True, cwd=ROOT)
    if p.returncode: raise SystemExit('pack.mjs failed: ' + p.stderr[-2000:])
    j = dict(fps=FPS, **({'placeholder': draft} if draft else {}), clips=lib); jt = mine('_lib.json'); json.dump(j, open(jt, 'w'), indent=1); os.makedirs(to, exist_ok=True)
    os.replace(tmp, os.path.join(to, who + '.glb')); os.replace(jt, os.path.join(to, who + '.json')); os.remove(raw)
    log(f'{who}: {len(stale)} solved ({", ".join(stale) or "nothing changed"}) in {t1 - t0:.1f} s, packed {len(clips)} clips in {time.time() - t1:.1f} s. {p.stdout.strip()}' + (f'\n  still stand-ins from the library: {", ".join(draft)}' if draft else ''))

def verify(who, names=None, log=print):
    """plays the published file like the game does and compares it with the solved clips. -> worst error in degrees and centimetres"""
    d = os.path.join(CACHE, who, f'_unpacked{os.getpid()}'); subprocess.run(['node', os.path.join(ROOT, 'tools/glb-unpack.mjs'), d, os.path.join(OUT, who + '.glb')], check=True, capture_output=True); f = os.path.join(d, who + '.glb'); g = R.GLB(f); r = R.Rig(who); lib = json.load(open(os.path.join(OUT, who + '.json')))['clips']; have = {a['name']: a for a in g.j['animations']}; w = (0., 0.)
    for n in names or authored(who):
        if n not in have or n not in lib: log(f'  {n}: NOT in the published file'); w = (999., 999.); continue
        c = M.build(who, n); a = have[n]; T = np.arange(c.N + 1) / FPS; ch = {(g.name[x['target']['node']], x['target']['path']): a['samplers'][x['sampler']] for x in a['channels']}; trs = {}
        for i, b in enumerate(g.name):
            t0, q0 = g.trs(i); o = [np.repeat(t0[None], len(T), 0), np.repeat(q0[None], len(T), 0)]
            for z, prop in enumerate(('translation', 'rotation')):
                if (b, prop) not in ch: continue
                s = ch[b, prop]; k, v = g.acc(s['input']).astype(float), g.acc(s['output']).astype(float); j = np.clip(np.searchsorted(k, T + 1e-6, 'right') - 1, 0, len(k) - 2); u = np.clip((T - k[j]) / (k[j + 1] - k[j]), 0, 1); o[z] = v[j] * (1 - u[:, None]) + v[j + 1] * u[:, None] if z == 0 else R.quat(R.rot_lerp(R.mat(v[j]), R.mat(v[j + 1]), u))
            trs[i] = o
        X, P = g.world(trs); deg = cm = 0
        for i, b in enumerate(g.name):
            if b not in r.ix or b in R.HELPERS: continue
            e = np.degrees(R.rot_angle(X[i], c.D[:, r.ix[b]] @ r.Rr[r.ix[b]])).max(); m = np.linalg.norm(P[i] - c.P[:, r.ix[b]], axis=1).max() * 100; deg, cm = max(deg, e), max(cm, m)
        ok = abs(lib[n]['duration'] - c.N / FPS) < 1e-3 and [e['n'] for e in lib[n]['events']] == [e[1] for e in c.ev]; log(f'  {n}: {deg:.2f} degrees, {cm:.2f} cm' + ('' if ok else '   JSON DOES NOT MATCH the clip file, build again')); w = (max(w[0], deg, 0 if ok else 999), max(w[1], cm))
    os.remove(f); os.rmdir(d); log(f'{who}: worst error of the published file {w[0]:.2f} degrees, {w[1]:.2f} cm'); return w
