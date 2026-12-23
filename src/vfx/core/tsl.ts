/** TSL with loose types. The shaders here are checked by the WGSL compiler and by eye, the generated node types only get in the way. */
import * as T from 'three/tsl';
const t = T as any;
/** any TSL node */
export type N = any;
export const {
  Fn, If, Loop, Break, Discard, Return, select, varying, uniform, uniformArray, storage, instancedArray, attributeArray, attribute, buffer, texture, texture3D, uv, mrt, output,
  float, int, uint, bool, vec2, vec3, vec4, ivec2, uvec2, mat2, mat3, mat4, color, array,
  positionGeometry, positionLocal, positionWorld, positionView, normalGeometry, normalLocal, normalWorld, vertexIndex, instanceIndex, frontFacing, screenCoordinate, screenUV, screenSize, viewportSize,
  cameraPosition, cameraViewMatrix, cameraWorldMatrix, cameraProjectionMatrix, modelWorldMatrix, modelViewMatrix,
  sin, cos, tan, atan, asin, acos, exp, exp2, log, log2, pow, pow2, pow3, pow4, sqrt, abs, sign, floor, ceil, round, fract, mod, min, max, clamp, saturate, mix, step, smoothstep, fwidth, dFdx, dFdy,
  dot, cross, normalize, length, distance, reflect, luminance, lessThan, greaterThan, equal, not, all, any, hash, oneMinus, negate, PI, PI2, HALF_PI,
  mx_noise_float, mx_fractal_noise_float, mx_noise_vec3, mx_worley_noise_float, triNoise3D, interleavedGradientNoise, rotate,
} = t;
export const TSL = t;
