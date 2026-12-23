/** Hand-set pixels of the retro hud. One letter = one pixel, see PAL. `half` art is mirrored to the right, `flip` art downwards. */
export const PAL: Record<string, string> = {
  k: '#14091f', K: '#2a1740', s: '#3b2c5e', S: '#5f5290', t: '#9088c8', T: '#dfe2ff',
  g: '#7a3410', G: '#c87018', y: '#f8b030', Y: '#ffe470', W: '#fffbe8',
  r: '#6e0a24', R: '#c81830', e: '#ff4838', E: '#ffa880',
  c: '#1c5f98', C: '#40c8f8', D: '#c8fbff', n: '#5a2c18', N: '#a8683a', L: '#e0a868',
  v: '#3c1a68', V: '#6a30a8', p: '#a860e0', b: '#182058', B: '#2848a8', u: '#5888e8',
  x: '#176a3a', X: '#30b84c', z: '#98f068', m: '#4a4458', M: '#857f98', w: '#ccc8d8',
};

/** the player: dark closed helm over the red mantle. 24 x 24 */
export const KNIGHT = { half: `
.........kkk
.......kkSST
.....kkSSStT
....kSSSSStT
...ksSSttStT
..ksSSttSStT
..ksSttSSStT
.kssSSSSSStT
.kttttttttTT
.ktTTTTTTTTW
.kkkkkkkkkkT
.kkkkkkkkkkt
.kttttttttTT
.kssSSSSSStT
.ksSkSkSkStT
.kssSSSSSStT
..ksSkSkSStT
..kssSSSSStT
...ksSSSSStT
..rrksSSSStT
.rRRrkksSSSt
rRReRRrkksSt
RReeRRRRrkks
ReeRRRReRRrk` };

/** Oswald: black helm, gilded crown of thorns, long slits, two red eyes. 26 x 28 */
export const OSWALD = { half: `
............y
...k.......kY
..kyk......kY
..kYyk....kGY
...kYyk...kyY
...kGYyk.kkyY
....kGYykykyY
.....kGYyYyyY
.....kgyYYyyW
....kgGyyyyyY
....kggGGGGGy
...kKssSSSStT
...kKsSStSStT
..kKssSttSStT
..kKGyyyyyyYW
..kgkkgkkgkkG
..kKSkkSkkSkt
..kKSkkSkkSkt
..kKSReRReRkt
..kKSeEReERkt
..kKSkkSkkSkt
..kKSkkSkkSkt
..kKSkkSkkSkt
...kSkkSkkSkt
...kgGyyyyyYW
....kKsSSSStT
.....kkKsSStT
.......kkkkkk` };

/** head of the mace, points right: three flanges of black steel, gilded collar and tip. 28 x 22, the lower half is the mirrored upper one */
export const MACE = { flip: `
............kk..............
...........kYyk.............
..........kYtSyk............
.........kYtSSsyk...........
.......kkYtSSSSsyk..........
......kGkkkSSSSSsyk.........
kkkkkkkyGkkkkkkkkkkyk.......
gggggkkYyktTttttSSskyk......
GgGGgGkYykSSSSSSsssskGk.....
yGyyGykWYkkkkkkkkkkkkyGkkk..
GgGGgGkYykTTTTTttttSkYYyyGkk` };

/** the potion. 20 x 28. i = inside of the glass, filled by code up to the level */
export const FLASK = { half: `
.........k
........kY
........kY
.......kky
......knNL
......knNL
.....kkkkk
.....kDDCC
......kkkk
......kGyY
.....kGyYY
.....kgGyy
....kkkkkk
...kDuiiii
..kDiiiiii
.kDuiiiiii
.kDiiiiiii
kDuiiiiiii
kDiiiiiiii
kDiiiiiiii
kDiiiiiiii
kuiiiiiiii
.kuiiiiiii
.kuuiiiiii
..kkuuiiii
.kGykkkkkk
.kgGGyyyyY
..kkkkkkkk` };

/** signs of the two bars of the player, 9 x 9 */
export const HEART = { full: `
.kkk.kkk.
kWEekeeRk
kEeeeeeRk
kEeeeeeRk
kReeeeeRk
.kReeeRk.
..kReRk..
...kRk...
....k....` };
export const BOLT = { full: `
....kkkkk
...kYzzXk
..kYzzXk.
.kYzzXkk.
kYzzzzzXk
kkkkzzXk.
..kzzXk..
.kzXkk...
.kkk.....` };

/** shows which entry of the pause window is chosen. 8 x 9 */
export const POINTER = { full: `
kk......
kYkk....
kYYykk..
kYyyyykk
kyyyyyGk
kyyyyGkk
kyyGkk..
kGkk....
kk......` };

/** small lock-on reticle 11 x 11 */
export const RETICLE = { full: `
.....y.....
.....Y.....
....kYk....
...k...k...
..k..k..k..
yYY.kWk.YYy
..k..k..k..
...k...k...
....kYk....
.....Y.....
.....y.....` };

/** input glyphs, 11 high */
export const GLYPHS: Record<string, { full?: string; half?: string }> = {
  mouse: { full: `
..kkkkk..
.kwwkwwk.
kwwwkwwwk
kwwwkwwwk
kwwwkwwwk
kkkkkkkkk
kwwwwwwwk
kwwwwwwMk
kwwwwwMMk
.kwwwMMk.
..kkkkk..` },
  stick: { full: `
...kkkkk...
.kkmmmmmkk.
.kmwwwwwmk.
kmwwwwwwwmk
kmwwwwwwwmk
kmwwwwwwwmk
kmwwwwwwwmk
kmwwwwwwwmk
.kmMMMMMmk.
.kkmmmmmkk.
...kkkkk...` },
  dpad: { full: `
...kkkkk...
...kwwwk...
...kwwwk...
kkkkMMMkkkk
kwwwkkkwwwk
kwwwkkkwwwk
kMMMkkkMMMk
kkkkwwwkkkk
...kwwwk...
...kMMMk...
...kkkkk...` },
};

/** four point star, three sizes */
export const STARS = [`
.Y.
YWY
.Y.`, `
...y...
...Y...
..YWY..
yYWWWYy
..YWY..
...Y...
...y...`, `
.....y.....
.....Y.....
.....Y.....
...y.W.y...
....YWY....
yYYWWWWWYYy
....YWY....
...y.W.y...
.....Y.....
.....Y.....
.....y.....`];
