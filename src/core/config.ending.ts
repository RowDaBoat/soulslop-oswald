/**
 * The two endings in seconds of wall time after the deadly blow (= after the flow changed), pauses not counted. Flow, effects, hud, music and sound effects all read these
 * numbers, so that they stay together. Slow motion is included.
 */
export const ENDING = {
  /** The last blow bends him back, he kneels and falls on his face. His body strikes the floor at `burst` (his clip's 'thud' event comes at the same moment): the light bursts out of
   *  him on the great hit of the music, he burns away until `burnt`, and meanwhile the words stand above him */
  victory: { burst: 4.6, burnt: 6.9, hit: 4.6, words: 4.9, prompt: 8.4 },
  /** First the knight's fall, then the words. `hit` = great hit of the music, the words can be read by then. `laugh` = Oswald's laughter */
  defeat: { words: 2.1, hit: 2.9, laugh: 3.9, prompt: 5.0 },
} as const;
