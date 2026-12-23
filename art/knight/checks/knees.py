"""how far plates of the knee come through the plate that covers them, all clips: worst value per frame, by angle across. pairs inner:outer"""
import bpy, sys, os, warnings, numpy as np
warnings.simplefilter('ignore')  # empty classes of knee angles
sys.dont_write_bytecode = True; K_ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [K_, os.path.join(os.path.dirname(K_), 'smith')]
from forge import *
from posing import Clips
K = Clips(os.environ['KNIGHT_WORK'] + '/poses.json'); ix, pose = K.ix, K.pose; B = Body('knight'); section('legs', B)
src = open(os.path.join(K_, 'motion.py')).read(); i, j = src.index('class Lite:'), src.index('def cuts(spec)'); exec(src[i:j]); P = {p.name: p for p in PARTS}
PAIRS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [f'{n}.{q}:Poleyn.{q}' for q in 'LR' for n in ('PoleynD', 'PoleynU', 'KneeDrum')]
for pair in PAIRS:
    a, b = pair.split(':'); m, o = Lite(P[a], 60), Lite(P[b], 80); keep = ~m.edge; res = []; ang = np.zeros(len(m.X)); worst = np.full(len(m.X), -1.)
    s = a[-1].lower(); kn, hip, an = B.head('calf_' + s), B.head('thigh_' + s), B.head('foot_' + s)
    for name, v in K.clips.items():
        M = pose(v[::2]); q = m.at(M)[0]; V, N = o.at(M); g = lambda p: np.array([p[0], p[2], -p[1], 1.]); T = np.einsum('fij,j->fi', M[:, ix['thigh_' + s], :3], g(hip)); C = np.einsum('fij,j->fi', M[:, ix['calf_' + s], :3], g(kn)); F = np.einsum('fij,j->fi', M[:, ix['calf_' + s], :3], g(an)); u, w = C - T, F - C; flex = np.degrees(np.arccos(np.clip((u * w).sum(1) / np.linalg.norm(u, axis=1) / np.linalg.norm(w, axis=1), -1, 1)))
        for f in range(len(q)):
            h = height(V[f], N[f], o.edge, o.side, q[f]); worst = np.fmax(worst, h); res.append((np.nanmax(h) * 1000 if np.isfinite(h).any() else np.nan, flex[f], name, f * 2 / 30))
    r = np.array([x[0] for x in res]); fl = np.array([x[1] for x in res]); print(f'{pair}: {len(r)} frames, {(r > .5).sum()} with more than .5 mm; by knee angle:', '  '.join(f'{lo}-{lo + 10}: {np.nanmax(r[(fl >= lo) & (fl < lo + 10)]):.1f} ({((fl >= lo) & (fl < lo + 10)).sum()})' for lo in range(0, 130, 10) if ((fl >= lo) & (fl < lo + 10)).any()))
    k = np.argsort(-np.nan_to_num(r, nan=-99))[:4]; print('   worst:', [(res[i][2], round(res[i][3], 2), round(res[i][0], 1), round(res[i][1])) for i in k])
    x = (m.X - kn) @ unit([.995, .025 * (1 if s == 'l' else -1), .098 * (1 if s == 'l' else -1)]) * 1000 * (1 if s == 'l' else -1); print('   by distance from the middle (mm, + outwards):', '  '.join(f'{lo}: {np.nanmax(worst[(x >= lo) & (x < lo + 12)]) * 1000:.1f}' for lo in range(-66, 66, 12) if ((x >= lo) & (x < lo + 12)).any()))
