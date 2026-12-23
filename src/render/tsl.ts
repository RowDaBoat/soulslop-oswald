/** TSL with loose types. The shader code in this module is checked by the WGSL compiler, not by TypeScript: the generated node types fight every second line. */
import * as T from 'three/tsl';
const t = T as any;
export const {
  Fn, If, Loop, Break, Discard, select, struct, outputStruct, mrt, pass, context, property, varying, varyingProperty, attribute, uniform, uniformArray, renderGroup, frameGroup, objectGroup,
  float, int, uint, bool, vec2, vec3, vec4, ivec2, ivec3, uvec2, mat3, mat4, color, array, overrideNodes, overrideNode, isolate, subBuild, vertexStage,
  texture, texture3D, uniformTexture, textureLoad, textureSize, cubeTexture, pmremTexture, sample, reference, convertToTexture,
  uv, screenUV, screenCoordinate, screenSize, viewportSize, vertexIndex, instanceIndex, frontFacing, faceDirection,
  positionGeometry, positionLocal, positionWorld, positionView, positionViewDirection, positionPrevious, positionWorldDirection,
  normalGeometry, normalLocal, normalView, normalViewGeometry, normalWorld, normalWorldGeometry, tangentLocal, tangentView, bitangentView, TBNViewMatrix, normalMap, transformNormalToView,
  modelWorldMatrix, modelViewMatrix, modelNormalMatrix, modelViewProjection, modelWorldMatrixInverse, modelPosition, modelScale,
  cameraPosition, cameraViewMatrix, cameraWorldMatrix, cameraProjectionMatrix, cameraProjectionMatrixInverse, cameraNear, cameraFar,
  materialColor, materialRoughness, materialMetalness, materialNormal, materialEmissive, materialReference, vertexColor,
  diffuseColor, diffuseContribution, specularColor, specularColorBlended, specularF90, roughness, metalness, emissive, output, ambientOcclusion, velocity,
  sin, cos, tan, atan, acos, asin, exp, exp2, log, log2, pow, pow2, pow3, pow4, sqrt, inverseSqrt, abs, sign, floor, ceil, round, fract, mod, min, max, clamp, saturate, mix, step, smoothstep, fwidth,
  dFdx, dFdy, dot, cross, normalize, length, distance, reflect, refract, luminance, lessThan, greaterThan, equal, not, all, any, bitAnd, shiftRight,
  PI, PI2, HALF_PI, EPSILON, INFINITY, time, deltaTime, hash, oneMinus, negate,
  F_Schlick, D_GGX, V_GGX_SmithCorrelated, BRDF_GGX, BRDF_Lambert, DFGLUT, EnvironmentBRDF, getDistanceAttenuation, getParallaxCorrectNormal,
  getViewPosition, getScreenPosition, getNormalFromDepth, interleavedGradientNoise, vogelDiskSample, perspectiveDepthToViewZ, viewZToPerspectiveDepth, isBackgroundDepth,
  mx_noise_float, mx_fractal_noise_float, mx_noise_vec3, mx_fractal_noise_vec3, mx_worley_noise_float, triNoise3D, mx_cell_noise_float,
  shadow, lightShadowMatrix, sRGBTransferOETF, sRGBTransferEOTF, agxToneMapping, acesFilmicToneMapping, neutralToneMapping, saturation, vibrance, hue, posterize,
  rotate, rotateUV, billboarding, spritesheetUV, matcapUV, equirectUV, OnObjectUpdate, OnBeforeFrameUpdate, nodeObject, packNormalToRGB, colorToDirection, directionToColor,
} = t;
export const TSL = t;
