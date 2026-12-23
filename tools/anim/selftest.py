"""anim test: does the tool still do what its manual says? For whoever changes the tool, the base rig, the armour or a weapon.
Three processes: the code and the walks printed in README.md, then for each character the examples, all finished clips and the published files."""
import os, re, subprocess, sys, time
import motion as M, checks as K, library as L, rig as R, draw as G
from motion import *

bad = []
def ok(name, good, info=''):
    print(f'  {"ok  " if good else "FAIL"} {name}{"   " + str(info) if info != "" else ""}', flush=True)
    if not good: bad.append(name)
def report(c, clean=True):
    """-> good?, text. clean: no `look` either"""
    X = K.run(c)[1]; X = [x for x in X if x[0] == 2 or clean]; return not X, '; '.join(f'{t} ({i})' for _, i, t in X)[:260]
def solved(who, name, f):
    c = M.Clip(who, name, M.stance_of(who)); f(c); c.solve(); return c

def manual():
    md = open(os.path.join(R.HERE, 'README.md')).read()
    def arms(c):
        if c.who == 'knight': c.weapon.key(0, arm=(60, -66, .92), blade=(8, -17)); c.shield.key(0, arm=(-26, -44), face=(-12, 4), rel='chest')
        else: c.weapon.key(0, arm=(84, -77, .985), blade=(8, -28))
    code = re.findall(r'```python\n(.*?)```', md, re.S)
    for b in code:
        if 'def clip' in b: g = {}; exec(b, g); ok('manual: the excerpt of light_1 runs without an error', *report(solved('knight', 'light_1', g['clip']), clean=False))
        else: ok('manual: the library walk', *report(solved('oswald', 'walk_f', lambda c: exec(b, dict(globals(), c=c)))))
    rows = re.findall(r'^\| (knight|Oswald) (`\w+`(?:, `\w+`)?) \| [^|]* \| (.*?) \| ([\d.]+) \|$', md, re.M); n = 0
    for who, names, rec, has in rows:
        for nm, rc in zip(re.findall(r'`(\w+)`', names), re.findall(r"`('.*?)`(?:, |$)", rec)):
            def f(c): w = eval(f'lib(c.who, {rc}.lock_feet()'); c.loops(w.n - 1); c.use(w); arms(c)
            c = solved(who.lower(), nm, f); g, t = report(c); n += 1; ok(f'manual: walk {who} {nm}', g and abs(c.speed - float(has)) < .006, t or f'{c.speed:.2f} m/s, the table says {has}')
    ok('manual: the code and the walks were found', len(code) == 2 and n >= 9, f'{len(code)} blocks, {n} walks')
    def ahead(c): c.loops(84, speed=1.1); c.step('l', 2, 36, to=(-.16, .49)); c.step('r', 44, 78, to=(.18, .47)); c.pelvis.key(0, u=-.08); arms(c)
    def aside(c): c.loops(80, speed=.5, heading=-90); c.step('l', 8, 34, to=(-.42, .10), land='flat'); c.step('r', 58, 86, to=(.12, -.02), land='ball'); c.pelvis.key(0, u=-.09); arms(c)
    ok('a walk made by hand', *report(solved('oswald', 'walk_f', ahead))); ok('a side step made by hand, across the end of the loop', *report(solved('oswald', 'strafe_l', aside)))
    have = set(dir(M)) | set(dir(L.Ctl)) | set(dir(M.Clip)) | {n for k in vars(M).values() if isinstance(k, type) for n in dir(k)} | set(dir(np)) | set(dir(__builtins__)) | set(__builtins__ if isinstance(__builtins__, dict) else ())
    gone = sorted(a for a in set(re.findall(r'`?\.?(\w+)\(', md)) if a not in have and len(a) > 1); ok('every function in the manual exists', not gone, ' '.join(gone))
    # mistakes are refused where they are made
    for what, f in {'too few values': lambda c: c.weapon.key(3, arm=(60, -20), blade=(20, 20)), 'a reach of 80': lambda c: c.weapon.key(3, arm=(60, -20, 80), blade=(20, 20)), 'an unknown ease': lambda c: c.weapon.key(3, blade=(20, 20), ease='smoth'),
                    'an unknown channel': lambda c: c.pelvis.key(3, trun=4), 'an unknown side': lambda c: c.step('left', 5, 14, to=(0, 0)), 'a step that ends before it starts': lambda c: c.step('l', 14, 5, to=(0, 0)),
                    'an unknown hand': lambda c: c.hand_l.key(4, 'claw'), 'an unknown library clip': lambda c: lib(c.who, 'walk-normal'), 'an unknown event': lambda c: pose_of('knight', 'light_1', 'hit_onn')}.items():
        try: f(M.Clip('knight', 't', M.stance_of('knight'))); ok(f'mistake: {what}', False, 'was accepted')
        except M.Mistake: ok(f'mistake: {what}', True)
    def late(c): c.frames(40); c.start(); c.chest.key(60, turn=20); c.step('l', 5, 20, to=(-.2, .1)); c.pivot('l', 14, 26, turn=20); c.finish()
    t = report(solved('knight', 't', late))[1]; ok('mistake: a key after the last frame', 'after the last frame' in t); ok('mistake: a foot that does two things at once', 'runs until' in t)

def character(who):
    import export as E
    g = R.skeleton_gap(who); ok(f'{who}: the published skeleton is the one of the tool', not g, g); g = G.weapon_gap(who); ok(f'{who}: the weapons have the agreed sizes', not g, g)
    ex = sorted(f[:-3] for f in os.listdir(M.clip_dir(who)) if f.startswith('_example') and f.endswith('.py'))
    for n in ex: ok(f'{who}: {n}', *report(M.build(who, n)))
    for n in E.authored(who): ok(f'{who}: {n}', *report(M.build(who, n), clean=False))
    a, p = E.verify(who, log=lambda s: None); ok(f'{who}: the published file plays what the clips say', a < .5 and p < .5, f'{a:.2f} degrees, {p:.2f} cm at most' if a < 900 else 'a clip is missing there: anim build ' + who)

def main(a):
    if a: manual() if a[0] == 'manual' else character(a[0]); return 1 if bad else 0
    t0 = time.time(); ps = [subprocess.Popen([sys.executable, '-B', os.path.join(R.HERE, 'cli.py'), 'test', x], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for x in ('manual', 'knight', 'oswald')]; code = 0; n = 0
    for p in ps: out = p.communicate()[0]; print(out, end=''); code |= p.returncode; n += out.count('  ok  ')
    print(f'{"FAIL" if code else "PASS"}   {n} checks ok, {time.time() - t0:.0f} s'); return code
