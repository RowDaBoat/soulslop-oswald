/** The gold of Oswald's magic: one ramp for everything he touches, from the white of the strike to the last red of a cooling crack. */
import { clamp, mix, pow, smoothstep, vec3, N } from '../core/tsl';
/** heat 0..1+ -> linear HDR colour, about 0 .. 14 */
export const goldHeat = (h: N): N => { const x = clamp(h, 0, 1.3).toVar(); return vec3(1, mix(.13, .82, pow(x, .85)), mix(.01, .5, pow(x, 2.4))).mul(x.mul(x).mul(7).add(x.mul(1.1))).mul(smoothstep(0, .08, x)); };
/** the same three tones for particles, picked on the CPU */
export const GOLD = { white: [9, 6.6, 3.4], hot: [7, 4.0, 1.1], gold: [4.6, 2.3, .42], amber: [2.6, .95, .12], red: [1.1, .22, .03] } as const;
