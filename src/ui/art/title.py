"""Bakes the title lettering: gold leaf over black iron, cut like a Roman inscription, worn along its ridges and edges.
   python3 -I src/ui/art/title.py <Cinzel variable ttf> <out.webp> [width] [seed]"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as nd
ttf, out = sys.argv[1:3]; WIDTH = int(sys.argv[3]) if len(sys.argv) > 3 else 1800; rng = np.random.default_rng(int(sys.argv[4]) if len(sys.argv) > 4 else 11)
WORD, SPACE, SS = 'OSWALD', .13, 2          # letter spacing in em, supersampling
PAD = .16                                   # room for the soft shadow, in em

# ---- the letters as a mask, with the kerning of the typeface
font = ImageFont.truetype(ttf, 1000); font.set_variation_by_axes([560])
xs, x = [], 0.
for i, c in enumerate(WORD): xs.append(x); x += (font.getlength(WORD[i:i + 2]) - font.getlength(WORD[i + 1:i + 2]) if i + 1 < len(WORD) else font.getlength(c)) / 1000 + (SPACE if i + 1 < len(WORD) else 0)
total = x + PAD * 2; px = WIDTH * SS / total; font = ImageFont.truetype(ttf, round(px)); font.set_variation_by_axes([560])
cap = -font.getbbox('H', anchor='ls')[1]; W = WIDTH * SS; H = int(cap + PAD * 2 * px); im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im); base = int(PAD * px + cap)
for c, q in zip(WORD, xs): d.text((round((PAD + q) * px), base), c, font=font, fill=255, anchor='ls')
A = np.asarray(im, np.float32) / 255; M = A > .5; print('size', W // SS, H // SS, 'cap', round(cap / SS), 'cap/height', round(cap / H, 4), 'base/height', round(base / H, 4), 'em/width', round(px / W, 5))

def noise(cell, aniso=1., oct=4, rot=0.):
    """fractal value noise, cell in pixels of the 1800 wide master"""
    n = np.zeros((H, W), np.float32); a, tot = 1., 0.
    for o in range(oct):
        s = max(1.5, cell * SS * WIDTH / 1800 / 2 ** o); gh, gw = int(H / (s / aniso)) + 4, int(W / s) + 4; g = rng.random((gh, gw)).astype(np.float32); y, x = np.mgrid[0:H, 0:W].astype(np.float32); ca, sa = np.cos(rot), np.sin(rot)
        n += a * nd.map_coordinates(g, [((y * ca + x * sa) / (s / aniso)) % (gh - 3) + 1, ((x * ca - y * sa) / s) % (gw - 3) + 1], order=1, mode='wrap'); tot += a; a *= .55
    n /= tot; lo, hi = np.percentile(n, [2, 98]); return np.clip((n - lo) / (hi - lo), 0, 1)

# ---- shape: the distance to the edge is the height, so every stroke gets two faces and a sharp ridge
D = nd.distance_transform_edt(M).astype(np.float32); K = SS * WIDTH / 1800      # one pixel of the 1800 wide master
h = D + (noise(18, oct=2) - .5) * 1.7 * K + (noise(5, oct=2) - .5) * .6 * K     # beaten by hand
h = nd.gaussian_filter(h, 1.0 * K); gy, gx = np.gradient(h); nz = 1.12; L = np.sqrt(gx * gx + gy * gy + nz * nz); N = np.stack([-gx / L, -gy / L, nz / L], -1)
R = np.stack([2 * N[..., 2] * N[..., 0], 2 * N[..., 2] * N[..., 1], 2 * N[..., 2] ** 2 - 1], -1)                             # reflection of the view ray (0,0,1)
def unit(v): v = np.array(v, np.float32); return v / np.linalg.norm(v)
def lobe(v, sharp): return np.clip(R @ unit(v), 0, 1) ** sharp
# metal has no colour of its own light, it mirrors the room: a torch high on the left, dim vaults above, moonlight from the right, embers below
torch, vault, moon, floor = (-.80, -.55, .30), (.10, -.95, .30), (.93, -.20, .28), (.1, .95, .3)
room = lambda c, v, p: np.array(c, np.float32) * lobe(v, p)[..., None]
E = np.full((H, W, 3), .035, np.float32) + room((1.25, .98, .66), torch, 2.2) + room((1.5, 1.25, .9), torch, 14) + room((.62, .56, .50), vault, 2.6) + room((.40, .42, .46), moon, 2.4) + room((.55, .62, .74), moon, 16) + room((.42, .17, .06), floor, 2.2)
grain = noise(2.2, oct=2); leaf = np.array([1.06, .765, .355], np.float32); C = E * leaf * (.80 + .40 * grain)[..., None]
rim = np.clip(D / K, 0, 6) / 6; C += np.array([1., .86, .60]) * ((1 - rim) * lobe(torch, 3) * .55 * grain)[..., None]        # the cut edge catches the torch
# ---- wear: the leaf is gone in patches, most of all on edges, ridges and towards the foot. Black iron shows
edge = np.exp(-D / (1.6 * K)); y = np.linspace(0, 1, H)[:, None]; patch = noise(46, oct=5); fine = noise(7, oct=3); scr = noise(60, aniso=26, oct=2, rot=-.42)
w = .50 * patch + .27 * fine + .30 * edge * fine + .13 * np.clip((y - .40) / .4, 0, 1) + .12 * (scr > .94); bare = np.clip((w - .655) / .05, 0, 1); lip = np.clip((w - .615) / .04, 0, 1) * (1 - bare)
iron = E * np.array([.15, .145, .15]) * (.6 + .8 * grain)[..., None] + .012
C = C * (1 - .45 * lip[..., None]) * (.82 + .30 * noise(90, oct=3))[..., None]; C = C * (1 - bare[..., None]) + iron * bare[..., None]; C *= (1 - .35 * np.exp(-D / (.8 * K)))[..., None]
C = C * .80 + C.mean(-1, keepdims=True) * np.array([1.06, 1., .88]) * .20      # aged, not new
C *= (1.10 - .34 * np.clip((y - .25) / .6, 0, 1))[..., None]; C = 1 - np.exp(-C * 1.42); C = np.clip(C, 0, 1) ** (1 / 1.18)
# ---- a dark breath behind the letters lifts them from any picture
sh = np.clip(nd.gaussian_filter(A, 9 * K) * 1.0 + nd.gaussian_filter(np.roll(A, int(2 * K), 0), 2.4 * K) * .75, 0, 1) * .80
a = A + (1 - A) * sh; rgb = C * (A / np.maximum(a, 1e-4))[..., None]
O = np.dstack([rgb, a]); O[..., :3] *= O[..., 3:]; O = O.reshape(H // SS, SS, W // SS, SS, 4)[:H // SS * SS].mean((1, 3)) if H % SS == 0 else np.asarray([nd.zoom(O[..., i], 1 / SS, order=1) for i in range(4)]).transpose(1, 2, 0)
O[..., :3] /= np.maximum(O[..., 3:], 1e-4); Image.fromarray((np.clip(O, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(out, quality=86, alpha_quality=92, method=6)
import os; print(os.path.getsize(out), O.shape)
