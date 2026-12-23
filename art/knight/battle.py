"""BATTLE: the blows this harness has taken. A cut is a plane through two points in the world, so one swing runs across every plate it met.
Stored per grid point as signed distance (in half widths), strength and depth of the dent; paint.kn_metal turns it into a sharp groove, dirty in one half of its length and bright in the other, with metal piled up on one side."""
import re
from forge import *

#        from                    to                      half width  share of the way where it struck, depth of the dent there (m)   plates           what happened
CUTS = [((-.080, -.153, 1.752), (-.028, -.249, 1.660), .0015, .30, .0014, r'Brow|Visor'),                      # sword over the right eye, across brow plate and visor
        ((-.020, -.072, 1.829), (-.047, -.052, 1.812), .0010, .40, .0018, r'Skull\.R'),                          # a short bite beside the comb
        ((.055, .022, 1.660), (-.050, .052, 1.590), .0013, .22, .0012, r'Nape'),                               # at the neck, from behind
        ((-.150, -.085, 1.345), (-.030, -.193, 1.238), .0017, .26, .0020, r'Breast|Plackart'),                 # the long one: from under his right arm down to the belly
        ((.062, -.176, 1.400), (.088, -.166, 1.388), .0009, .50, .0016, r'Breast'),                             # point of a spear, slid off after an inch
        ((.198, -.127, 1.514), (.262, -.082, 1.466), .0015, .70, .0018, r'(Pauldron|Spaudler).*\.L'), ((.160, .085, 1.525), (.250, .073, 1.442), .0012, .25, .0014, r'(Pauldron|Spaudler).*\.L'),
        ((-.180, .090, 1.505), (-.272, .040, 1.420), .0014, .36, .0016, r'(Pauldron|Spaudler).*\.R'),
        ((.206, .030, 1.612), (.212, .046, 1.548), .0012, .20, .0016, r'Haute\.L'),
        ((-.206, -.128, .868), (-.176, -.147, .846), .0011, .45, .0014, r'TassetF\.R'), ((-.118, -.140, 1.045), (-.058, -.166, 1.000), .0010, .30, .0012, r'Fauld')]

def scars(parts):
    n = 0
    for p in parts:
        hit = [(np.array(a), np.array(b), w * 1.18, at, deep) for a, b, w, at, deep, names in CUTS if re.match(names, p.name)]
        if not hit: continue
        P = p.P.astype(float); N = p.N.astype(float); S = np.full(P.shape[:2], 12.); K = np.zeros(P.shape[:2]); D = np.zeros(P.shape[:2]); best = np.full(P.shape[:2], 9.)
        for i, (a, b, w, at, deep) in enumerate(hit):
            mid = (a + b) / 2; len_ = np.linalg.norm(b - a); far = np.linalg.norm(P - mid, axis=-1); near = far < len_ * .5
            if near.sum() < 4: continue
            nn = unit(N[near].mean(0)); d = b - a; m = unit(np.cross(d, nn)); q = P - a; t = (q @ d) / (d @ d); s = q @ m + .0007 * noise3(np.stack([t * 4, 0 * t + i * 3.1, 0 * t], -1), 7)
            k = smooth(-.02, max(at, .12), t) * smooth(1.02, at + .10, t); h = w * (.22 + .78 * k); q_ = np.stack([(t - at) * len_ / .0125, s / .0085], -1); D = np.maximum(D, deep * np.exp(-(q_ ** 2).sum(-1)) * (np.abs((P - mid) @ nn) < .05)); g = (far < len_ * .75) & (np.abs((P - mid) @ nn) < .07) & (np.abs(s) < best)      # deepest where the blade struck, running out to a hair at both ends; round that place the plate is pushed in
            S = np.where(g, np.clip(s / h, -12, 12), S); K = np.where(g, k * (np.abs(s) < .0085), K); best = np.where(g, np.abs(s), best); n += int((g & (np.abs(s) < h) & (k > .1)).any())
        p.at['gs'], p.at['gm'], p.at['gd'] = S.astype(np.float32), K.astype(np.float32), D.astype(np.float32)
    return n
