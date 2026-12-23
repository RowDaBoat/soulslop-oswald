/** The controls of the brief and all words of the game, in one place for both looks. Names are the brief's own ("Right Click", "R1", "DPad Up").
 *  A binding is a row of parts: '@key:Shift', '@mouse:right', '@stick:r', '@pad:R1', '@dpad:up', '@face:a', '@arrows:ud' are drawn glyphs, everything else is text. */
export type Part = string;
export interface ControlRow { action: string; short: string; kbm: Part[]; pad: Part[] }

export const CONTROLS: ControlRow[] = [
  { action: 'Move', short: 'Move', kbm: ['@key:W', '@key:A', '@key:S', '@key:D'], pad: ['@stick:l', 'Left Stick'] },
  { action: 'Turn the camera', short: 'Camera', kbm: ['@mouse:move', 'Mouse Move'], pad: ['@stick:r', 'Right Stick'] },
  { action: 'Lock on, release', short: 'Lock on', kbm: ['Tap', '@key:Shift'], pad: ['@stick:rc', 'Right Stick Click'] },
  { action: 'Switch target', short: 'Next target', kbm: ['@mouse:middle', 'Middle Click'], pad: ['@stick:r', 'Right Stick'] },
  { action: 'Light attack', short: 'Light attack', kbm: ['@mouse:right', 'Right Click'], pad: ['@pad:R1'] },
  { action: 'Heavy attack', short: 'Heavy attack', kbm: ['Hold', '@key:Shift', '+', '@mouse:right', 'Right Click'], pad: ['@pad:R2'] },
  { action: 'Raise the shield', short: 'Shield', kbm: ['Hold', '@mouse:left', 'Left Click'], pad: ['Hold', '@pad:L1'] },
  { action: 'Parry', short: 'Parry', kbm: ['Hold', '@key:Shift', '+', '@mouse:left', 'Left Click'], pad: ['@pad:L2'] },
  { action: 'Drink a potion', short: 'Potion', kbm: ['@key:1'], pad: ['@dpad:up', 'DPad Up'] },
  { action: 'Swap the style', short: 'Swap style', kbm: ['@key:F1', 'or', '@key:T'], pad: ['@pad:Start'] },
  { action: 'Pause', short: 'Pause', kbm: ['@key:Esc'], pad: ['@pad:Select'] },
];

/** short hints beside the hud elements, by device */
export const HINT = {
  potion: { mouse: '@key:1', gamepad: '@dpad:up' },
  any: { mouse: '@any:mouse', gamepad: '@face:any' },
  retry: { mouse: '@key:Space', gamepad: '@cross:x' },
} as const;

/** What nobody guesses. The fight tells it one after the other in the lower right corner, each until it was done once: Shift is tapped for the lock and held for the other two */
export const LESSONS = [
  { id: 'lock', text: 'Lock on', mouse: ['Tap', '@key:Shift'], gamepad: ['@stick:rc'] },
  { id: 'heavy', text: 'Heavy attack', mouse: ['Hold', '@key:Shift', '+', '@mouse:right'], gamepad: ['@pad:R2'] },
  { id: 'parry', text: 'Parry', mouse: ['Hold', '@key:Shift', '+', '@mouse:left'], gamepad: ['@pad:L2'] },
] as const;
export type Lesson = typeof LESSONS[number]['id'];

/** how to use the pause panel, its last line */
export const LEGEND: readonly { text: string; mouse: Part; gamepad: Part }[] = [
  { text: 'Choose', mouse: '@arrows:ud', gamepad: '@dpad:ud' }, { text: 'Change', mouse: '@arrows:lr', gamepad: '@dpad:lr' },
  { text: 'Confirm', mouse: '@key:Enter', gamepad: '@face:a' }, { text: 'Resume', mouse: '@key:Esc', gamepad: '@face:b' },
];

export const TEXT = {
  title: 'Oswald', subtitle: 'Gilded Dark Knight', press: 'Press any button', retry: 'Retry',
  victory: 'Boss Vanquished', defeat: 'Defeated in Battle',
  kbm: 'Keyboard & Mouse', pad: 'Gamepad', paused: 'Paused', locked: 'Locked on',
  style: { souls: 'Souls-like', retro: 'Retro-arcade' }, wait: 'preparing \u2026', place: 'Undercroft of the Drowned Priory', skip: 'Press again to skip',
  /** the first thing the pause panel says */
  rest: { fight: 'Oswald has not moved. He waits.', victory: 'He will not get up again.', defeat: 'He stands over you, and he is in no hurry.' },
  /** entries of the pause panel. `short` for the pixel look, `note` is read while the entry is chosen */
  menu: {
    resume: { name: 'Resume', short: 'Resume' },
    restart: { name: 'Restart the fight', short: 'Restart the fight', note: 'Back to the gate, with full health and five potions. Oswald is whole again, too.' },
    volume: { name: 'Volume', short: 'Volume', note: 'Music, voices and steel.' },
    mouse: { name: 'Mouse speed', short: 'Mouse speed', note: 'How far the camera turns when the mouse moves.' },
    invert: { name: 'Look up and down', short: 'Look up/down', note: 'Inverted: the mouse or the stick forward looks down.' },
    quality: { name: 'Picture quality', short: 'Picture', note: 'Light and sharpness change at once, the fineness of the surfaces when the page is loaded again.' },
  },
  tilt: ['Normal', 'Inverted'], quality: ['Low', 'Medium', 'High'],
  /** the licences (CC BY) ask for these names wherever the game is shown. The wording comes from docs/credits/audio.md */
  credits: [
    'Music: \u201cJuggernaut\u201d and \u201cFate and Fortune\u201d by Scott Buckley',
    '(CC BY 4.0, scottbuckley.com.au), adapted.',
    'Voices: Michel Baradari (CC BY 3.0, opengameart.org), adapted.',
  ],
  /** for a picture of few lines. The hard spaces keep the names of the licences in one piece */
  creditsShort: ['Music: \u201cJuggernaut\u201d and \u201cFate and Fortune\u201d by Scott Buckley (CC\u00a0BY\u00a04.0), adapted. Voices: Michel\u00a0Baradari (CC\u00a0BY\u00a03.0), adapted.'],
} as const;
