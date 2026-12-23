"""
The realistic set. Recordings (all CC0 or CC-BY, see sources.json) layered with synthesis. The rule for a blow: a transient that cuts, a material that tells
what was hit, a body that gives the weight, and a tail that tells where.
"""
import sys
from kit import *

STEEL = [(1, 1.0, 1.0), (1.51, .8, .8), (2.09, .62, .75), (2.76, .7, .6), (3.62, .5, .5), (4.45, .42, .42), (5.68, .3, .35), (6.9, .22, .28), (8.33, .16, .2)]
def ring(f, t60, t, bright=1.0, beat=2.2):
    """a blade that was struck: inharmonic partials, high ones die first"""
    return modes([f * a for a, _, _ in STEEL], [t60 * d for _, d, _ in STEEL], [g * bright ** k for k, (_, _, g) in enumerate(STEEL)], t, .004, beat)
clash = lambda i: hit(pk('sn_clash', f'sword_clash.{i % 10 + 1}.'))
SWING = [13, 29, 33, 36, 40, 42, 43, 30, 16, 20]
swing = lambda i: hp(pk('qb_swosh', f'swosh-{SWING[i % len(SWING)]:02d}'), 190, 3)
def swell(x, at, longest=9.0):
    """moves the loudest moment of a recorded swing to `at` seconds: silence in front, or its beginning cut off"""
    k = int(np.argmax(rms_env(x, .02))) - sec(at); y = np.concatenate([np.zeros(-k), x]) if k < 0 else x[k:]; y = y[:sec(longest)]; return fade(norm(y, 0), .012, min(.12, len(y) / SR * .4))


# ================================================================ the knight
@sound('sw_light', 5)
def _(i):
    t = r(.34, .4); a = air(t, 700, 3300 + 260 * i, .42, .17, .8); b = hp(air(t, 3000, 9000, .4, .11, .7, 0), 3500); s = swell(speed(swing(i), r(1.15, 1.35)), .42 * t, t * .8)
    steel = bp(noise(t), 2600, 2750, 1) + .7 * bp(noise(t), 4300, 4500, 1) + .5 * bp(noise(t), 6900, 7200, 1); steel = norm(steel * bell(len(steel), .46, .16) ** 1.2, 0)
    return mix((a, -1), (b, -8), (s, -9), (steel, -16))
@sound('sw_heavy', 4)
def _(i):
    t = r(.52, .6); a = air(t, 320, 1900 + 150 * i, .46, .2, .7, -2.2); b = hp(air(t, 2200, 6800, .46, .13, .7, -.5), 2600); s = swell(speed(swing(i + 4), r(.78, .9)), .46 * t, t * .9); w = norm(lp(noise(t, -3), 260) * bell(sec(t), .45, .17), 0)
    steel = norm((bp(noise(t), 1900, 2000, 1) + .7 * bp(noise(t), 3300, 3450, 1) + .5 * bp(noise(t), 5200, 5450, 1)) * bell(sec(t), .5, .17), 0)
    return mix((a, -1), (b, -8), (s, -7), (w, -8), (steel, -15))
@sound('sw_ghost', 3, -15)
def _(i):
    # the pale light of the blade: breath and glass, no attack
    t = 1.0; k = np.arange(sec(t)) / SR; e = np.minimum(1, k / .12) ** 1.4 * np.exp(-np.maximum(0, k - .12) / .24); y = np.zeros(len(k))
    for f in (1396.9, 2093, 2794, 4186, 5588): f *= 1 + r(-.004, .004); y += np.sin(2 * np.pi * f * k * (1 + .012 * np.exp(-k / .1)) + r(0, 6)) * (.5 + .5 * np.sin(2 * np.pi * r(5, 11) * k + r(0, 6))) / (f / 1396.9) ** .7
    return mix((y * e, -12), (hp(noise(t), 5200) * e * (.6 + .4 * np.sin(2 * np.pi * 13 * k)), -19), (air(.7, 1500, 5200, .3, .2, 2.5), -14))


def plate_blow(i, low, depth, size=0.0, dent=1.0):
    """steel on plate: the clash, the dented sheet, the man behind it"""
    c = semi(clash(i), size + r(-.6, .6)); sheet = [('rd_metalwood', 'metal_hit_01'), ('rd_break', 'metal_hit_04'), ('rd_metalwood', 'metal_hit_03'), ('rd_break', 'metal_hit_02'), ('rd_break', 'metal_hit_05'), ('rd_metalwood', 'metal_hit_05')][i % 6]
    s = semi(hit(pk(*sheet)), -3.5 + size); pipe = semi(hit(fs(244983), .5), -5 + size + r(-1, 1)); body = drop(low * 2.4, low, .26, .022, .24); thud = lp(hit(fs(449955), .22), 420)
    crunch = bp(rng.standard_normal(sec(.06)), 900, 3600, 1) * decay(sec(.06), .05)
    return mix((norm(transient(c, 5), 0), -3), (norm(s, 0), -5 + dent), (norm(pipe, 0), -11 + dent), (body, -5 + depth), (norm(thud, 0), -7 + depth), (norm(crunch, 0), -9))
@sound('hit_light', 6, -10.5)
def _(i): x = plate_blow(i, 74, 0); return room(sat(norm(x, -1), 5), .22, -17)
@sound('hit_heavy', 4, -9.5, deep=-7, mid=1.5)
def _(i):
    x = plate_blow(i + 2, 56, 3, -3.5, 2.5); big = norm(semi(hit(fs(329515), 1.4), -2), 0); rattle = norm(hit(take(fs(378670), i), .5), 0); return room(sat(norm(mix((x, 0), (big, -5), (norm(hp(big, 260), 0), -7), (rattle, -14, .05)), -1), 6), .4, -15)
@sound('hit_finisher', 3, -10, deep=-6, mid=3)
def _(i):
    # goes on top of a hit: tears the plate open and leaves a ring in the hall
    tear = norm(hit(pk('rd_metalwood', f'metal_sheet_0{(1, 3, 6)[i]}')), 0); q = norm(ring(587 * (1, 1.06, .94)[i], 1.5, 1.7, 1.02), 0); boom = drop(120, 38, .7, .05, .6); crack = norm(hit(take(fs(843339), i), .4), 0); return sat(norm(mix((tear, -4), (q, -12), (boom, -2), (crack, -8), (norm(clash(i + 5), 0), -7)), -1), 4)


@sound('shield_up', 3)
def _(i):
    a = norm(hit(pk('kn_rpg', ('dropLeather', 'cloth3', 'handleSmallLeather')[i]), .3), 0); b = norm(hit(take(fs(805470), 3 + i * 2), .2), 0); c = norm(semi(hit(pk('rd_metalwood', f'wood_misc_0{(2, 5, 7)[i]}'), .25), -4), 0); return mix((a, -2), (b, -13, .05), (c, -5, .035), (air(.24, 300, 1300, .4, .2), -8))
@sound('shield_down', 2)
def _(i): a = norm(hit(pk('kn_rpg', ('cloth2', 'cloth4')[i]), .35), 0); b = norm(semi(hit(pk('rd_metalwood', f'wood_misc_0{(3, 8)[i]}'), .25), -5), 0); return mix((a, -2), (b, -7, .06), (norm(hit(take(fs(805470), 1 + i), .15), 0), -17, .09))
def wood_steel(i, low, big):
    s = norm(hit(fs(370203), .8), 0); s = semi(s, (-1, 0, -2, .8, -3)[i % 5] - big); w = [('rd_metalwood', 'wood_slam_04'), ('rd_metalwood', 'wood_hit_08'), ('rd_metalwood', 'wood_slam_01'), ('rd_metalwood', 'wood_hit_09'), ('qb_impact', 'ImpactWood')][i % 5]
    w = norm(semi(hit(pk(*w)), -2.5 - big), 0); m = norm(semi(hit(pk('rd_metalwood', ('metal_slam_01', 'metal_hit_03', 'metal_sheet_05', 'metal_sheet_06', 'metal_hit_01')[i % 5])), -4 - big), 0); c = norm(hit(clash(i + 1), .3), 0)
    return mix((s, -1), (w, -1), (m, -5), (semi(c, -5), -9), (drop(low * 2.3, low, .3, .028, .28), -3), (norm(lp(hit(fs(449955), .25), 380), 0), -6))
@sound('block', 5, -10, mid=1.5)
def _(i): return room(sat(norm(wood_steel(i, 66, 0), -1), 5), .26, -16)
@sound('block_heavy', 3, -9, deep=-6, mid=2.5)
def _(i):
    x = wood_steel(i + 1, 46, 3); d = norm(hit((fs(218890), fs(406197), fs(475313))[i], .7), 0); crack = norm(hit(pk('rd_metalwood', f'wood_breaking_0{i % 2 + 1}'), .4), 0); return room(sat(norm(mix((x, 0), (semi(d, -3), -4), (crack, -8, .02), (drop(70, 30, .9, .08, .8), -5)), -1), 6), .5, -14)


@sound('parry', 4, -9, tail=False)
def _(i):
    """
    The sound of the game. A crack that cuts through everything, a hammer-on-anvil body, then a clear steel tone (F, at home in both keys of the music)
    that sings for three seconds and beats slowly, with sparks falling in the first half second.
    """
    f = 1396.9 * (1, 1.0, .891, 1.0)[i]; t = 3.4
    sing = ring(f / 2, 2.9, t, 1.02, 1.3) + .8 * ring(f, 2.1, t, .92, 2.4); k = np.arange(sec(t)) / SR; sing *= 1 + .16 * np.sin(2 * np.pi * (3.1 + .4 * i) * k) * np.minimum(1, k / .3)
    strike = norm(hit(fs(760636)), 0); strike = semi(strike, (0, 1.5, -1.5, .7)[i]); blade = semi(hit(fs(320521), 2.4), (-2, -.5, -4, 1)[i]); c1, c2 = norm(clash(i), 0), norm(clash(i + 4), 0); anvil = norm(semi(hit((fs(270588), fs(270589))[i % 2]), -3), 0)
    crack = hp(rng.standard_normal(sec(.012)), 2500) * decay(sec(.012), .009); body = drop(330, 92, .16, .018, .15)
    def spark(j): d = r(.004, .02); fr = r(5200, 13000); return tone((fr, fr * r(.6, .95)), d * 3) * decay(sec(d * 3), d * 2) * r(.2, 1) ** 2
    sparks = grains(.75, lambda s: 260 * np.exp(-s / .18), spark, lambda s: np.exp(-s / .22))
    y = mix((norm(sing, 0), -6.5), (strike, -5), (norm(blade, 0), -9), (c1, -5), (c2, -9, .011), (anvil, -7), (norm(crack, 0), -5), (body, -5), (norm(sparks, 0), -15, .01)); y = peak(y, 3400, 1.5, .8); return fade(sat(norm(y, -.5), 3.5), .0005, 1.1)
@sound('parry_fail', 2, -10)
def _(i): c = norm(hit(clash(i + 6), .25), 0); g = norm(semi(hit(fs(611767), .7), -4), 0); return room(sat(norm(mix((c, -5), (g, -6), (norm(semi(hit(pk('rd_metalwood', 'metal_slam_01')), -3), 0), -4), (wood_steel(i, 70, 1), -4), (norm(semi(hit(pk('rd_metalwood', 'metal_spring_01'), .3), -6), 0), -16)), -1), 5), .25, -17)
@sound('parry_try', 2)
def _(i): s = norm(hit(pk('sn_sword', f'sword.{(5, 2)[i]}'), .35), 0); return mix((air(.3, 500, 2300, .36, .17), 0), (s, -16, .04), (norm(hit(pk('kn_rpg', ('cloth3', 'cloth4')[i]), .3), 0), -9))
@sound('guard_break', 2, -9, mid=2)
def _(i):
    w = norm(hit((fs(434146), fs(536777))[i]), 0); s = norm(semi(hit(fs(475313), 1.2), -4), 0); k = norm(hit(pk('rd_metalwood', f'wood_breaking_0{i + 1}')), 0); m = ring(196, 1.6, 1.8, .9, 3); g = np.arange(sec(1.2)) / SR; fall = np.sin(2 * np.pi * np.cumsum(210 * np.exp(-g / .35) + 48) / SR) * np.exp(-g / .32)
    clatter = norm(hit(take(fs(587443), i), .9), 0); return room(sat(norm(mix((w, -2), (s, -3), (k, -5), (norm(m, 0), -11), (norm(fall, 0), -4), (clatter, -14, .16), (drop(120, 40, .6, .04, .5), -1), (norm(clash(i + 2), 0), -8)), -1), 6), .5, -14)


WALK = lambda: takes(fs(816017), -26, .1)
@sound('step', 8, -13)
def _(i):
    """iron shoe on wet stone: heel, sole, a little water, a little plate"""
    w = WALK(); a = norm(hit(w[(i * 3) % len(w)], .2), 0); h = norm(hit(pk('hd_steps', ('step_metal (2)', 'step_metal (3)', 'step_metal (4)', 'step_metal.')[i % 4]), .22), 0); b = takes(fs(521590), -28); b = norm(hit(b[i % len(b)], .2), 0)
    k = norm(hit(pk('rd_metalwood', f'metal_hit_0{(2, 4, 5)[i % 3]}'), .09), 0); wet = norm(hit(pk('rd_sfx2', f'footstep_wet_0{i % 3 + 1}'), .32), 0); p = norm(bp(hit(fs(841834), .3), 700, 7000), 0)
    x = mix((lp(a, 2600), -2), (b, -6, .006), (h, -8), (semi(k, -6 + r(-2, 2)), -15, .004), (wet, -9 + r(-2, 1), .012), (p, -15 + r(-3, 2), .02), (drop(150, 62, .09, .014, .08), -4)); return room(x, .16, -18)
def rattle(i, speed_=1.0, dark=20000):
    t = takes(fs(770065), -24, .09, .05); x = norm(hit(t[(i * 5 + 1) % len(t)], .32), 0); s = takes(fs(388829), -26, .07); y = norm(hit(s[(i * 3) % len(s)], .22), 0); z = norm(hit(take(fs(805470), i), .2), 0); q = mix((bp(x, 350, 9000), -2), (semi(y, -5), -9, .015), (semi(z, -4), -10, .05)); return lp(speed(q, speed_), dark)
@sound('plate', 6, -14)
def _(i): return rattle(i)
@sound('cloth', 4, -15)
def _(i): a = norm(hit(pk('kn_rpg', f'cloth{i + 1}'), .45), 0); return mix((bp(a, 140, 6500), 0), (air(.3, 250, 1100, .4, .25, .7, -2), -7))


@sound('player_hit', 4, -9, deep=-6, mid=2.5)
def _(i):
    """the mace meets a man in armour"""
    m = norm(semi(hit((fs(406197), fs(640204), fs(329515), fs(475313))[i], 1.0), -2), 0); s = norm(semi(hit(pk('rd_metalwood', ('metal_slam_01', 'metal_sheet_06', 'metal_sheet_05', 'metal_hit_03')[i])), -5), 0); f = norm(lp(hit(pk('qb_impact', f'ImpactMeat0{i % 2 + 1}')), 1500), 0); c = norm(semi(clash(i + 3), -6), 0)
    k = norm(hp(rng.standard_normal(sec(.09)), 500) * decay(sec(.09), .08), 0); d = norm(bp(semi(hit(pk('rd_metalwood', f'metal_sheet_0{(1, 3, 6, 2)[i]}'), .5), -4), 260, 5200), 0)
    x = mix((m, -4), (s, -4), (f, -4, .004), (c, -8), (norm(lp(k, 3400), 0), -8), (d, (-8, -4, -8, -9)[i], .006), (drop(150, 44, .4, .03, .36), (0, -3, 0, 0)[i]), (norm(hit(take(fs(587443), i), .5), 0), -15, .07)); return room(sat(norm(x, -1), 7), .3, -15)


# ---------------------------------------------------------------- his voice
def man(x, pitch=0.0, size=1.0, wet=.45): return helmet(semi(denoise(hp(x, 80), amount=1.2), pitch), size, wet)
@sound('p_hurt', 5, -12)
def _(i): return man(hit(pk('mb_human', f'pain{(1, 2, 3, 4, 6)[i]}')), -1.5)
@sound('p_effort', 5, -13)
def _(i): x = [lambda: fs(342229), lambda: fs(342231), lambda: pk('hd_yell', '1yell7'), lambda: pk('hd_yell', '1yell9'), lambda: pk('hd_yell', '3grunt4')][i](); return man(hit(x, .45), (-1, -1, -2.5, -2.5, -1)[i])
@sound('p_heavy', 3, -12)
def _(i): return man(hit((fs(661242), fs(507730), pk('hd_yell', '3yell3'))[i], .8), (-2, -2, -2)[i])
@sound('p_death', 2, -12)
def _(i): return man(hit(pk('mb_human', ('die2', 'deathh')[i])), -2.5)
@sound('p_breath', 3, -14)
def _(i):
    # out and in, no voice in it: he has no air left for that
    t = takes(fs(321669), -22, .15, .2); a, b = ((0, 1), (3, 2), (0, 6))[i]; x = lambda j, l: norm(fade(hit(t[j % len(t)], l), .05, .16), 0); return man(mix((x(a, .85), 0), (x(b, .6), -4, (.66, .86, .7)[i])), (-1.5, -2, -3)[i], 1, .3)
@sound('body_fall', 3, -10, mid=2.5)
def _(i):
    b = norm(hit((fs(417994), fs(504626), fs(346695))[i], 1.3), 0); c = norm(hit(take(fs(587443), i), 1.1), 0); d = norm(hit(take(fs(378670), i + 1), .7), 0); return room(sat(norm(mix((b, 0), (semi(c, -3), -9, .02), (semi(d, -2), -12, .21), (drop(120, 45, .32, .03, .3), 0), (rattle(i + 2), -11, .36), (norm(clash(i + 7), 0), -19, .05)), -1), 5), .35, -15)
@sound('body_kneel', 2, -11, deep=-4, mid=6)
def _(i): return room(mix((norm(hit(fs(346695), .5), 0), -1), (norm(semi(hit(pk('rd_metalwood', f'metal_hit_0{(3, 1)[i]}')), -4), 0), -8), (rattle(i), -8, .05), (drop(120, 60, .18, .02, .16), -2)), .3, -16)


# ------------------------------------------------------------------ the flask
@sound('uncork', 2, -13)
def _(i): t = takes(fs(575527), -24, .3); c = norm(hit(t[i % len(t)], .3), 0); g = norm(hit(pk('rd_sfx2', f'glass_0{(1, 4)[i]}'), .3), 0); return mix((c, 0), (hp(norm(hit(fs(347353), .25), 0), 500), -15), (semi(g, -2), -14, .09))
@sound('drink', 2, -13)
def _(i):
    # three swallows. The recordings hiss, so the noise comes off first and every swallow gets a soft end
    x = fs((501948, 243635)[i]); s = takes(gate(denoise(x, amount=2.2), -34, .05, .05), -22, .2); a = [norm(fade(hit(q, .3), .004, .14), 0) for q in (s * 3)[:3]]; d = norm(gate(denoise(hit(fs(574077), .6), amount=2), -30, .05, .06), 0)
    return helmet(mix((d, -4), *[(semi(q, (0, -1, .8)[k]), -1 - k, .16 + k * .3) for k, q in enumerate(a)]), 1, .3)
@sound('heal', 2, -13, tail=False)
def _(i):
    """warmth flowing back: a low glow, a soft fifth of glass, breathy voices"""
    t = 2.4; k = np.arange(sec(t)) / SR; e = np.minimum(1, k / .22) ** 1.3 * np.exp(-np.maximum(0, k - .3) / .62); y = np.zeros(len(k))
    for j, f in enumerate((174.6, 349.2, 523.3, 698.5, 880, 1046.5, 1396.9)):
        d = j * .045; q = np.clip((k - d) / .16, 0, 1) * np.exp(-np.maximum(0, k - d) / (.9 - j * .06)); y += q * (np.sin(2 * np.pi * f * k + r(0, 6)) + .5 * np.sin(2 * np.pi * f * 1.004 * k + r(0, 6))) / (1 + j * .32)
    v = np.zeros(len(k))
    for f in (349.2, 523.3, 698.5): v += signal.sawtooth(2 * np.pi * np.cumsum(f * (1 + .006 * np.sin(2 * np.pi * 5 * k + r(0, 6)))) / SR)
    v = sum(g * bp(v, a, b, 1) for a, b, g in ((480, 640, 1), (900, 1100, .6), (2400, 2800, .2))); tw = grains(1.5, lambda s: 26 * np.exp(-s / .6), lambda j: modes([r(2600, 6200)], [r(.25, .6)], [r(.2, 1)], .6)); return fade(mix((norm(y * e, 0), -2), (norm(v * e, 0), -9), (norm(tw, 0), -17, .1), (air(1.1, 250, 1500, .3, .22, .7, -2), -9)), .004, .6)
@sound('flask_empty', 2, -14)
def _(i): g = norm(hit(pk('rd_sfx2', f'glass_0{(4, 1)[i]}'), .3), 0); return mix((semi(g, -4), -2), (norm(hit(pk('rd_metalwood', f'wood_hit_0{(5, 7)[i]}'), .2), 0), -8), (semi(g, -6), -9, .11))
@sound('flask_drop', 1, -13)
def _(i): return mix((norm(hit(pk('rd_sfx2', 'glass_05')), 0), -2), (norm(hit(pk('rd_break', 'glass_hit_01')), 0), -10, .06), (rattle(3), -9))
@sound('heart', 2, -13, deep=0)
def _(i):
    a = drop(88, 42, .2, .03, .17); b = drop(76, 38, .24, .03, .2); s = lp(hit(fs(141624), .5), 160) if i else np.zeros(10); return lp(mix((a, 0), (b, -3, .2), (norm(s, 0), -6), (lp(rng.standard_normal(sec(.05)), 300) * decay(sec(.05), .05), -16)), 700)


# ==================================================================== Oswald
@sound('b_step', 6, -10, deep=-4, mid=5)
def _(i):
    """twice a man's height in black plate: the floor answers before the metal does"""
    t = takes(fs(669719), -20, .3); a = norm(semi(hit(t[i % len(t)], .5), -3), 0); h = takes(fs(397596), -24, .3); b = norm(semi(hit(h[i % len(h)], .8), -2), 0); m = norm(lp(semi(hit(pk('rd_metalwood', ('metal_slam_01', 'metal_hit_03', 'metal_sheet_05')[i % 3])), -9), 1800), 0)
    grit = norm(crumbs(.4, 60, 700, 3200, .003, .015, .12), 0); slap = norm(bp(hit(t[(i + 2) % len(t)], .2), 300, 3000), 0); return room(sat(norm(mix((a, -2), (b, -1), (slap, -2), (m, -4, .012), (drop(84, 31, .55, .045, .5), -3), (norm(rattle(i, .62, 2600), 0), -10, .06), (grit, -17, .02)), -1), 5), .45, -15)
@sound('b_plate', 4, -14)
def _(i): t = takes(fs(587443), -22, .2); return mix((norm(rattle(i + 1, .58, 3200), 0), -1), (norm(lp(semi(hit(t[i % len(t)], .6), -9), 2200), 0), -7, .05), (norm(lp(semi(hit(fs(505669), .5), -7), 1800), 0), -9, .02))
def giant_air(t, lo, hi, at=.44, w=.19, rate=17, after=None):
    """a flanged mace is a slow propeller"""
    a = air(t, lo, hi, at, w, .8, -2.5, .55, rate, after); b = norm(lp(noise(t, -4), 150) * bell(sec(t), at + .02, w, 2.0, after), 0); c = hp(air(t, hi, hi * 3.2, at, w * .7, .6, -1.2, .4, rate * 1.07, after and after * .7), 700); return mix((a, 0), (b, -6), (c, -8))
@sound('mace_whoosh', 4, -12)
def _(i):
    # gathers speed for three quarters of a second and is fastest right before it lands
    t = 1.2; at = .76 / t; s = swell(speed(hp(pk('qb_swosh', f'swosh-{(39, 37, 19, 22)[i]:02d}'), 90), .5), .72, t); k = swell(fs(475135), .7, t); return mix((giant_air(t, 120, 780 + 60 * i, at, .27, r(14, 18), .13), 0), (s, -7), (k, -8))
@sound('mace_circle', 3, -11.5)
def _(i):
    # a whole turn takes one and a third seconds: it comes round once on the far side, once right in front of the listener
    t = 1.95; a = giant_air(t, 110, 600, .2, .11, 14); b = giant_air(t, 130, 860 + 60 * i, .54, .15, 18, .13); s = swell(speed(swing(i + 3), .42), .53 * t, t); return mix((a, -3.5), (b, 0), (s, -7), (tone((44, 62), t) * bell(sec(t), .5, .24), -11))
@sound('mace_glow', 3, -15)
def _(i):
    t = 1.3; k = np.arange(sec(t)) / SR; e = np.minimum(1, k / .28) ** 1.5 * np.exp(-np.maximum(0, k - .32) / .3); f0 = (174.6, 155.6, 185)[i]; y = sum(np.sin(2 * np.pi * f0 * h * k * (1 + .01 * k) + r(0, 6)) * (1 + .4 * np.sin(2 * np.pi * r(4, 9) * k)) / h ** .8 for h in (1, 2.01, 2.99, 4.03, 5.4, 6.8)); b = norm(semi(hit(fs(616335), 2), -2), 0)[:sec(t)]; return mix((norm(y * e, 0), -3), (b * e[:len(b)], -8), (bp(noise(t), 2500, 7000) * e, -22))


def stone_break(i, big):
    """the floor under the mace: slap, crack, crush"""
    a = norm(hit((fs(522099), take(fs(512243), 0), take(fs(512243), 1), take(fs(512243), 2))[i % 4], .9), 0); b = norm(hit(fs(513694), .7), 0); c = norm(semi(hit(take(fs(843339), i), .6), -2), 0); s = norm(hit(pk('qb_impact', 'ImpactStone')), 0); return mix((semi(a, -2 - big), -2), (semi(b, -4 - big), -6), (c, -6), (semi(s, -5), -5))
def clang(i, low): p = norm(semi(hit(fs(244983)), -8 - low), 0); a = norm(semi(hit((fs(270588), fs(270589))[i % 2]), -14 - low), 0); return mix((p, -3), (a, -5), (norm(ring(118 - low * 6, 1.5, 1.7, .86, 3), 0), -6))
@sound('mace_hit', 4, -9, deep=-6, mid=3)
def _(i):
    deb = norm(crumbs(1.7, 95, 800, 4800, .004, .034, .42), 0); fall = norm(hit(pk('rd_break', f'rock_falling_0{(1, 5, 9, 3)[i]}')), 0); slap = hp(rng.standard_normal(sec(.03)), 1400) * decay(sec(.03), .022); x = mix((stone_break(i, 0), 1), (norm(hp(stone_break(i + 1, -2), 320), 0), -5, .003), (norm(slap, 0), -5), (clang(i, 0), -7), (drop(108, 33, .95, .06, .8), -4), (deb, -10, .04), (semi(fall, -4), -10, .24), (norm(lp(hit(fs(703248), 2.2), 4500), 0), -10, .03)); return sat(norm(x, -1), 7)
@sound('mace_slam', 3, -8, tail=False, deep=-5, mid=4.5)
def _(i):
    """both hands. The room moves"""
    deb = norm(crumbs(3.2, 150, 600, 4600, .005, .05, .8), 0); f = norm(hit((fs(703247), fs(703248), fs(703247))[i], 3.6), 0); f = semi(f, (0, -2, -3)[i]); boom = norm(hit(fs(671375), 2.8), 0); g = norm(hit(fs(339320), 2.6), 0); crack = norm(hit(pk('rd_break', f'rock_breaking_0{i + 1}')), 0)
    slap = hp(rng.standard_normal(sec(.04)), 900) * decay(sec(.04), .03); x = mix((stone_break(i, 3), 2), (norm(hp(stone_break(i + 1, 0), 300), 0), -5, .004), (norm(slap, 0), -5), (clang(i, 3), -7), (drop(128, 27, 2.0, .08, 1.6), -2), (boom, -8), (g, -10), (f, -5, .02), (deb, -11, .06), (semi(crack, -5), -5, .012), (semi(hit(take(fs(512243), i + 1), .8), -7), -4, .09)); return fade(sat(norm(x, -1), 9), .0006, 1.0)
@sound('mace_drag', 1, -15.5, loop=True)
def _(i):
    # iron on concrete and stone on stone, slowed down to the weight of the thing. Left a little uneven: pressed flat it sounds like a motor
    T = 3.9; iron = tile(norm(compress(speed(fs(383794)[sec(1):sec(6)], .8), -24, 2.2, .01, .15), 0), T); stone = tile(norm(speed(fs(321488)[sec(.05):sec(1.6)], .7), 0), T); n = len(iron)
    w = noise(T, -4)[:n]; w = norm(bp(w, 34, 110, 1) * (1 + .7 * np.sin(2 * np.pi * 11 * np.arange(len(w)) / SR)), 0); chat = norm(crumbs(T, 55, 500, 2600, .003, .02, 99), 0)[:n]
    return loopable(sat(norm(hp(mix((iron, 0), (stone, 0), (w, -16), (chat, -19)), 45), -2), 2.5), 3.4, .45)


@sound('shockwave', 2, -11, tail=False)
def _(i):
    """a golden ring runs over the floor: a gong without an attack, wind behind it, grit on top"""
    t = 2.3; k = np.arange(sec(t)) / SR; e = np.minimum(1, k / .05) * np.exp(-k / .5); w = sweep(noise(t, -1), 260 + 2600 * np.exp(-k / .32) * np.minimum(1, k / .08), .8, 'band') * np.minimum(1, k / .06) * np.exp(-k / .38); g = norm(semi(hit(fs(316642), 3), (-5, -7)[i]), 0)[:sec(t)]
    y = sum(np.sin(2 * np.pi * f * k * (1 - .02 * k) + r(0, 6)) / (1 + j * .3) for j, f in enumerate((87.3, 174.6, 262.4, 351, 523, 705, 1049))) * e; gl = grains(1.3, lambda s: 60 * np.exp(-s / .4), lambda j: modes([r(2200, 7000)], [r(.1, .4)], [r(.2, 1)], .4), lambda s: np.exp(-s / .5)); return fade(sat(norm(mix((norm(w, 0), 0), (g, -5), (norm(y, 0), -5), (tone((70, 34), t) * e, -8), (norm(gl, 0), -12, .03), (norm(crumbs(1.4, 110, 1200, 5200, .003, .016, .5), 0), -17)), -1), 4), .002, .8)
GLASS = (1, 2.32, 4.25, 6.63, 9.38)
def glass(f, t60, t, bend=0.0):
    """a rubbed or struck glass ring"""
    k = np.arange(sec(t)) / SR; y = np.zeros(len(k))
    for j, m in enumerate(GLASS):
        if f * m > 19000: break
        q = f * m * (1 + bend * np.exp(-k / .14)); w = 2 * np.pi * np.cumsum(q) / SR; y += (.62 * np.sin(w + r(0, 6)) + .38 * np.sin(w * (1 + 2.6 / (f * m)) + r(0, 6))) * 10 ** (-3 * k / (t60 / (1 + .7 * j))) / (1 + j * 1.25)
    return y
@sound('conjure', 3, -13, tail=False)
def _(i):
    t = 1.25; k = np.arange(sec(t)) / SR; e = (np.minimum(1, k / .42) ** 2) * np.exp(-np.maximum(0, k - .42) / .3); f = (523.3, 587.3, 698.5)[i]; y = sum(glass(f * m, 3, t, -.22) * g for m, g in ((1, 1), (1.5, .6), (2, .5))) * e; rise = sweep(noise(t, -.5), 700 + 4200 * np.minimum(1, k / .5) ** 2, 3, 'band') * e
    sp = grains(1.0, lambda s: 20 + 70 * min(1, s / .4), lambda j: modes([r(3000, 9000)], [r(.06, .22)], [r(.2, 1)], .22), lambda s: min(1, s / .4) * np.exp(-max(0, s - .45) / .2)); return fade(mix((norm(y, 0), -1), (norm(rise, 0), -9), (norm(sp, 0), -15), (norm(lp(noise(t, -3), 300) * e, 0), -8), (hit(fs(271370), 1.0) * 1.0, -4, .42)), .004, .35)
@sound('throw', 3, -12)
def _(i): f = (523.3, 587.3, 698.5)[i]; g = glass(f, .8, .8, .22) * np.exp(-np.arange(sec(.8)) / SR / .22); s = norm(hit(fs(515625)), 0); return mix((air(.5, 420, 2600, .26, .16, .8, -1.5), 0), (speed(s, .8), -5), (norm(g, 0), -5), (drop(160, 70, .2, .03, .16), -6), (hp(air(.4, 4000, 10000, .25, .14), 4500), -14))
@sound('circlet_loop', 1, -16, loop=True)
def _(i):
    # spins eight times a second. Every partial fits into the loop a whole number of times, so there is no seam
    L = 2.0; n = sec(L); k = np.arange(n) / SR; q = lambda f: round(f * L) / L; y = np.zeros(n)
    for j, (f, a) in enumerate(((523.3, 1), (785, .55), (1213, .5), (2222, .3), (3470, .2), (4900, .1))): y += a * np.sin(2 * np.pi * q(f) * k + 1.7 * j) * (1 + .55 * np.sin(2 * np.pi * (8 if j % 2 else 6) * k + j)) + .5 * a * np.sin(2 * np.pi * q(f * 1.004) * k)
    w = loopable(bp(noise(L + .6, -1), 900, 5200, 1), L, .5) * (1 + .6 * np.sin(2 * np.pi * 8 * k)); return mix((norm(y, 0), -3), (norm(w, 0), -11))
@sound('circlet_burst', 4, -11, tail=False)
def _(i):
    a = norm(hit(pk('rd_break', f'glass_breaking_0{(1, 3, 6, 2)[i]}')), 0); b = norm(hit((fs(371094), fs(637659), fs(558969), fs(418194))[i], .9), 0); f = (1046.5, 1174.7, 932.3, 1396.9)[i]; ch = sum(glass(f * m, 1.5, 1.9) * g for m, g in ((1, 1), (1.335, .7), (2, .5)))
    gr = grains(1.7, lambda s: 70 * np.exp(-s / .35), lambda j: modes([r(2400, 8800)], [r(.12, .5)], [r(.2, 1)], .5), lambda s: np.exp(-s / .5)); return fade(sat(norm(mix((a, -3), (b, -6), (norm(ch, 0), -7), (norm(gr, 0), -10, .015), (drop(190, 52, .4, .03, .34), -1), (air(.6, 500, 3800, .12, .12, .7, -1), -6)), -1), 3), .0006, .6)


# ------------------------------------------------- what he is about to do. Three voices that cannot be confused
@sound('tell_light', 2, -13)
def _(i):
    """one hand lifts the mace: iron slides on iron, rising"""
    P = 1.55; t = 2.05; k = np.arange(sec(t)) / SR; e = np.minimum(1, .1 + .9 * k / P) ** 1.8 * np.exp(-np.maximum(0, k - P) / .13); s = swell(speed(pk('sn_sword', f'sword.{(7, 1)[i]}'), .5), P - .06, t); u = sum(np.sin(2 * np.pi * np.cumsum(f * (.78 + .36 * np.minimum(1, k / P) ** 1.5)) / SR + r(0, 6)) / (1 + j * .5) for j, f in enumerate((311, 470, 742, 1130, 1660))) * e
    return mix((lp(s, 5200), -6), (norm(u, 0), -3), (norm(lp(semi(hit(fs(481788), .9), -5), 2400), 0), -11, .1), (norm(rattle(i, .6, 2600), 0), -13, .25), (giant_air(t, 90, 380, P / t, .3, 9, .1), -4))
@sound('tell_heavy', 2, -12, mid=3)
def _(i):
    """both hands: a horn from below the ground that climbs until it has to fall"""
    P = 2.15; t = 2.75; k = np.arange(sec(t)) / SR; e = np.minimum(1, k / P) ** 1.7 * np.exp(-np.maximum(0, k - P) / .15); f = 43.65 * (1 + .5 * np.minimum(1, k / P) ** 2) * (1, 1.06)[i]; y = np.zeros(len(k))
    for d in (-.004, 0, .005): y += signal.sawtooth(2 * np.pi * np.cumsum(f * (1 + d)) / SR) + .6 * signal.sawtooth(2 * np.pi * np.cumsum(f * 1.5 * (1 - d)) / SR)
    y = sweep(sat(norm(y, 0), 6), 160 + 1500 * e, .9) * e; g = sum(np.sin(2 * np.pi * np.cumsum(f * m) / SR + r(0, 6)) / m ** .3 for m in (8, 12, 16, 24)) * e ** 1.6; return mix((norm(y, 0), -1), (norm(g, 0), -10), (norm(lp(semi(hit(fs(481787), 1.6), -7), 1800), 0), -12, .3), (norm(sweep(noise(t, -2), 200 + 2400 * e, 1.2, 'band') * e, 0), -7), (norm(rattle(i + 2, .55, 2400), 0), -14, .2), (norm(rattle(i + 4, .55, 2400), 0), -12, 1.2))
@sound('tell_circlet', 2, -13, tail=False)
def _(i):
    """the free hand opens: three glasses and a choir that breathes in"""
    t = 1.9; k = np.arange(sec(t)) / SR; e = np.minimum(1, k / .5) ** 1.2 * np.exp(-np.maximum(0, k - .6) / .4); y = mix(*[(glass(f, 2.4, t) * .8, -j * 1.5, j * .09) for j, f in enumerate(((349.2, 523.3, 830.6), (349.2, 554.4, 830.6))[i])])[:len(k)]; v = np.zeros(len(k))
    for f in (174.6, 261.6, 349.2, 415.3):
        for d in (-.004, .003): v += signal.sawtooth(2 * np.pi * np.cumsum(f * (1 + d + .005 * np.sin(2 * np.pi * r(4.6, 5.6) * k + r(0, 6)))) / SR)
    v = sum(g * bp(v, a, b, 1) for a, b, g in ((380, 560, 1), (820, 1050, .7), (2500, 2900, .16))) * e; return fade(mix((norm(y, 0), -2), (norm(v, 0), -4), (norm(sweep(noise(t), 900 + 3000 * np.minimum(1, k / .6), 2, 'band') * e, 0), -14)), .004, .5)


# ---------------------------------------------------------------- his voice: a man's shout an octave down, an animal under it, all inside iron
def giant(man_, beast, p_man, p_beast, length, mix_beast=-4, drive=7, shapes=None):
    a = norm(semi(hit(denoise(hp(man_, 70), amount=1.1)), p_man), 0) if man_ is not None else np.zeros(sec(.1)); b = norm(semi(hit(beast), p_beast), 0); x = mix((a, 0), (b, mix_beast)); x = x[:sec(length)] if len(x) > sec(length) else x
    sub = lp(np.abs(hp(x, 60)) - np.mean(np.abs(x)), 90) if len(x) else x; x = mix((x, 0), (norm(hp(sub, 28), 0), -9)); x = fade(x, .004, min(.35, length * .3)); x = helmet(sat(norm(x, -2), drive), 1.9, .5); return lp(x, 5200)
@sound('b_grunt', 5, -12)
def _(i):
    m = [lambda: pk('hd_yell', '3grunt1'), lambda: pk('hd_yell', '3grunt6'), lambda: pk('hd_yell', '2yell9'), lambda: pk('hd_yell', '3grunt2'), lambda: pk('hd_yell', '3yell4')][i](); return giant(m, pk('ad_monster', f'monster-{(2, 5, 8, 9, 3)[i]}.'), -9, -3, .95)
@sound('b_hurt', 4, -12)
def _(i): m = [lambda: pk('hd_yell', '1yell1'), lambda: pk('hd_yell', '2yell1'), lambda: pk('hd_yell', '1yell8'), lambda: pk('hd_yell', '3yell3')][i](); return giant(m, pk('mb_monster', ('painb', 'pains', 'painr', 'paind')[i]), -8.5, -4, .9)
@sound('b_roar', 2, -10, tail=False)
def _(i):
    """0 when he stands up, 1 when he has lost half his blood"""
    b = (fs(429083), fs(345736)[sec(1.5):])[i]; a = giant(pk('hd_yell', ('3yell16', '3yell2')[i]), b, (-9, -7)[i], (-5, -4)[i], 3.4, 0, 9); c = norm(lp(semi(hit(pk('tz_roar', '')), (0, 2)[i]), 900), 0)[:sec(3.6)]; return fade(sat(norm(mix((a, 0), (c, -6)), -1), 4), .01, .9)
@sound('b_stagger', 2, -11)
def _(i): return giant(pk('hd_yell', ('2yell10', '2yell3')[i]), pk('mb_monster', ('deathr', 'deathb')[i]), -9, -5, 1.7, -2, 8)
@sound('b_death', 1, -10, tail=False)
def _(i):
    a = giant(pk('hd_yell', '3yell6'), fs(435149), -10, -6, 4.4, -1, 9); c = norm(lp(semi(hit(fs(414498)), -4), 1100), 0)[:sec(5.0)]; x = mix((a, 0), (c * np.linspace(.4, 1, len(c)), -7), (giant(pk('hd_yell', '3grunt3'), fs(222523), -12, -4, 2.4, 0), -7, 3.1)); return fade(sat(norm(x, -1), 4), .01, 1.4)
@sound('b_laugh', 1, -12, tail=False)
def _(i):
    # satisfied, deep in the throat
    x = giant(None, fs(344903), 0, -5, 2.6, 0, 6); y = giant(None, fs(222523), 0, -3, 2.8, 0, 6); return fade(mix((x, 0), (y, -3, 1.2)), .02, .9)
@sound('b_kneel', 2, -10, deep=-4, mid=5)
def _(i): h = takes(fs(397596), -24, .3); return room(sat(norm(mix((norm(semi(hit(h[(i * 2) % len(h)], 1), -4), 0), 0), (norm(lp(semi(hit((fs(475313), fs(406197))[i], 1.2), -9), 1700), 0), -5), (norm(rattle(i, .5, 2400), 0), -5, .07), (norm(bp(hit(h[(i + 1) % len(h)], .4), 260, 2600), 0), -6), (drop(92, 31, .8, .05, .7), 1), (norm(crumbs(.8, 60, 700, 3200, .003, .018, .25), 0), -19, .03)), -1), 6), .5, -15)
@sound('b_fall', 2, -8.5, tail=False, deep=-5, mid=3.5)
def _(i):
    h = takes(fs(397596), -24, .3); c = [norm(lp(semi(hit(take(fs(587443), j + i), 1.2), -8), 2800), 0) for j in range(3)]; x = mix((norm(semi(hit(h[i], 1.4), -5), 0), 0), (norm(semi(hit(fs(218890), 1.6), -8), 0), -3), (norm(semi(hit(fs(475313), 1.4), -10), 0), -4, .05), (drop(110, 26, 1.8, .07, 1.5), 2), (c[0], -8, .06), (c[1], -10, .42), (c[2], -14, .85), (norm(rattle(i + 1, .5, 2600), 0), -11, 1.2), (norm(hit(fs(703248), 2.6), 0), -11, .03)); return fade(sat(norm(x, -1), 7), .0008, .9)


# ================================================================== the room
@sound('gate_open', 1, -13, tail=False)
def _(i):
    """the winch lifts the portcullis within 1.7 seconds and locks it"""
    w = norm(speed(pk('bt_winch', 'Marker #9'), .8), 0)[:sec(1.85)]; w = fade(w, .03, .2); g = norm(semi(fs(336888)[sec(.05):sec(2.6)], -4), 0)[:sec(1.8)]; c = norm(speed(hit(fs(405417)), .75), 0); s = norm(lp(semi(fs(352829)[sec(1):sec(4)], -3), 900), 0)[:sec(1.9)]; k = norm(semi(hit(pk('rd_metalwood', 'metal_slam_01')), -5), 0)
    return fade(mix((lp(w, 6000), -2), (lp(fade(g, .1, .3), 4200), -14), (c, -8, .02), (fade(s, .1, .3), -9), (k, -4, 1.68), (drop(100, 45, .4, .03, .35), -4, 1.68), (semi(c, -3), -12, 1.72)), .03, .5)
@sound('gate_close', 1, -9, tail=False, deep=-7, mid=3)
def _(i):
    """falls for half a second, strikes the sill, jumps once"""
    T = .53; d = norm(semi(hit(fs(406197), 2.6), -5), 0); f = norm(semi(hit(fs(475313), 1.4), -7), 0); c = norm(speed(hit(fs(167917)), .8), 0); h = norm(hit(take(fs(397596), 0), 1.4), 0); run = norm(speed(pk('bt_winch', 'Marker #9'), 1.7), 0)[:sec(T)] * np.linspace(.15, 1, sec(T)) ** 1.5; again = norm(semi(hit(pk('rd_metalwood', 'metal_slam_01')), -7), 0)
    return fade(sat(norm(mix((run, -11), (d, 0, T), (f, -3, T), (semi(h, -3), -2, T), (drop(96, 29, 1.5, .07, 1.2), -1, T), (norm(ring(142, 2, 2.4, .85, 3), 0), -9, T), (again, -9, T + .17), (semi(c, -3), -12, T + .22), (norm(crumbs(1.4, 70, 700, 3600, .004, .024, .4), 0), -15, T + .02)), -1), 5), .004, 1.0)
@sound('torch', 3, -18, loop=True)
def _(i):
    a = (fs(350757), fs(414767), fs(387128))[i]; x = a[sec(3 + i * 4):sec(10 + i * 4)]; x = hp(x, 90); x = compress(x, -30, 2, .001, .05); L = 5.6 + .37 * i; b = noise(len(x) / SR, -4); k = np.arange(len(x)) / SR; fl = bp(b, 60, 420, 1) * (1 + .5 * np.sin(2 * np.pi * 7.3 * k + 2 * np.sin(2 * np.pi * .9 * k))); return loopable(mix((norm(hp(x, 210, 4), 0), -3), (norm(fl, 0), -21)), L, .5)
@sound('drip', 6, -16)
def _(i): t = takes(fs(249806), -26, .12); x = [lambda: fs(348022), lambda: fs(349873), lambda: t[0], lambda: t[1 % len(t)], lambda: t[2 % len(t)], lambda: takes(fs(696438), -24, .15)[0]][i](); x = semi(hit(x, .35), (-2, -5, -3, -1, -4, -3)[i]); return mix((norm(x, 0), 0), (semi(norm(x, 0), -3), -9, .13))
@sound('chain', 5, -16)
def _(i):
    # hardly pitched and kept bright: lower or duller they sound like coins and typewriters. The hall takes the edge off anyway
    drag, soft, drop, click = (hit(fs(k), l) for k, l in ((167914, 2.6), (167913, 2.6), (559589, 1), (167916, 2.6)))
    x = (drag, mix((drop, 0), (speed(drop, .9), -3, .34), (drop, -8, .7)), mix((speed(drag, .86), 0), (drop, -5, 1.1)), mix((drop, 0), (drag, -3, .05), (soft, -5, .5)), mix((drag, 0, .2), (click, -7), (drop, -6, 1.3)))[i]
    return lp(semi(x, (-1.5, -2, -1, -2.6, -2)[i]), 9500)
@sound('groan', 2, -16)
def _(i): return lp(speed(hit((fs(481787), fs(625616))[i], 3.2), (.6, .55)[i]), 1900)


# ================================================================= interface
@sound('lock_on', 1, -14)
def _(i): k = norm(hit(pk('rd_metalwood', 'metal_hit_04'), .06), 0); return mix((k, -4), (modes([1396.9, 2793.8, 4400], [.3, .2, .1], [1, .5, .2], .35), -5, .012), (drop(300, 180, .05, .01, .05), -10))
@sound('lock_off', 1, -15)
def _(i): k = norm(hit(pk('rd_metalwood', 'metal_hit_04'), .05), 0); return mix((semi(k, -4), -5), (modes([932.3, 1864.7], [.2, .12], [1, .4], .25), -7, .008))
@sound('ui_confirm', 1, -14, tail=False, deep=-6, mid=4)
def _(i): return fade(mix((drop(140, 58, .5, .03, .45), 0), (modes([349.2, 523.3, 698.5, 1396.9], [1.2, 1.0, .8, .5], [1, .6, .4, .2], 1.4), -9, .01), (norm(hit(pk('rd_metalwood', 'metal_hit_01'), .3), 0), -14)), .001, .5)
@sound('ui_start', 1, -11, tail=False)
def _(i):
    b = norm(speed(hit(fs(62964), 6), .84), 0); b = b[:sec(5.2)]; g = norm(hit(fs(260972), 5), 0); s = fs(260972)[:sec(.9)][::-1]; k = norm(semi(hit(pk('rd_metalwood', 'metal_hit_01'), .3), -6), 0); return fade(sat(norm(mix((drop(130, 50, .5, .03, .4), -7), (k, -15), (norm(s, 0) * np.linspace(0, 1, len(s)) ** 2, -10), (b, -4, .88), (lp(g, 2600), -7, .88), (drop(98, 29, 2.4, .08, 2), 0, .88)), -1), 3), .001, 2.0)
@sound('ui_pause', 1, -15)
def _(i): return mix((norm(lp(hit(pk('kn_rpg', 'bookClose'), .25), 2500), 0), -2), (drop(130, 70, .2, .02, .16), -5))
@sound('ui_style', 1, -13)
def _(i): return mix((air(.6, 300, 4200, .5, .25, 1.5), 0), (glass(698.5, .9, .8), -10, .16), (drop(110, 50, .35, .04, .3), -5, .28))


if __name__ == '__main__': build('souls', sys.argv[1:])
