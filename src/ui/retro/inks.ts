/** Colours of the retro letters. Ramps run from the top row of a letter to its bottom row. */
import type { Ink } from './pixels';
import { PAL } from './sprites';

const K = PAL.k;
const gold = ['#fffbe8', '#fff3b0', '#ffe470', '#ffc83c', '#f8a828', '#e07c18', '#b85410', '#8a3a10'];
const hot = ['#fff0d0', '#ffd0a0', '#ff9060', '#ff5038', '#e02838', '#a81030'];
const ice = ['#ffffff', '#e0fcff', '#a0f0ff', '#58d0ff', '#3098e8', '#2060b0'];

/* the 8 pixel arcade face */
export const GOLD: Ink = { ramp: gold, outline: [K], shadow: '#3a1048' };
export const WHITE: Ink = { ramp: ['#ffffff', '#ffffff', '#f0f0ff', '#d8dcff', '#b8c0f0', '#98a0d8'], outline: [K] };
export const HOT: Ink = { ramp: hot, outline: [K], shadow: '#3a0818' };
export const ICE: Ink = { ramp: ice, outline: [K], shadow: '#101850' };
export const DIM: Ink = { ramp: ['#a8a4c0', '#8c88a8'], outline: [K] };
/* the same, twice as large */
export const GOLD2: Ink = { ...GOLD, double: true, outline: ['#4a1408', K] };
export const HOT2: Ink = { ...HOT, double: true, outline: ['#3a0818', K] };
export const ICE2: Ink = { ...ICE, double: true, outline: ['#101850', K] };

/* the 5 pixel face for small print */
/** small print */
export const PRINT: Ink = { ramp: ['#d0ccf0', '#bcb8e0', '#a4a0cc'], outline: [K] };
export const TINY: Ink = { ramp: ['#ffffff', '#e8e8ff', '#c0c4f0'], outline: [K] };
export const TINY_GOLD: Ink = { ramp: ['#fff6b8', '#ffdc58', '#f8b030'], outline: [K] };
export const PLAIN: Ink = { ramp: ['#e8e8ff', '#c4c8f4'] };
export const PLAIN_GOLD: Ink = { ramp: ['#ffe470', '#f8b030'] };
export const CAPS: Ink = { ramp: [K] };

/* blackletter: chrome gold with a dark horizon, blood for the defeat */
export const LOGO: Ink = {
  ramp: ['#fffbe8', '#fff3a8', '#ffe470', '#ffd048', '#ffb830', '#f09020', '#d86c18', '#a84410', '#702410', '#c06018', '#f8a030', '#ffd050'],
  hi: '#fffdf0', lo: '#7a2c10', outline: ['#2a0c30', '#7a1848', '#14091f'], shadow: '#0a0414', shadowAt: [2, 3], double: true,
};
export const SUB: Ink = { ramp: ['#ffffff', '#e0fcff', '#a0e8ff', '#60b8f8', '#4080e0'], hi: '#ffffff', outline: ['#101850', K], gap: 1 };
/** what he is called, in very small letters */
export const TAG: Ink = { ramp: ice.slice(0, 4), outline: [K], gap: 1 };
export const WIN: Ink = {
  ramp: ['#fffbe8', '#fff3a8', '#ffe470', '#ffd048', '#ffb830', '#f09020', '#d86c18', '#a84410', '#d07018', '#ffb838'],
  hi: '#fffdf0', lo: '#8a3410', outline: ['#3a1010', K], shadow: '#0a0414', shadowAt: [1, 2],
};
export const LOSE: Ink = {
  ramp: ['#ffe4c8', '#ffb898', '#ff8068', '#ff5040', '#f03038', '#d82038', '#b81434', '#940c2c', '#b01030', '#e83038'],
  hi: '#fff0e0', lo: '#68061f', outline: ['#28040f', K], shadow: '#0a0204', shadowAt: [1, 2],
};
