/** Which pixels belong to the threads and which to the sheet: by the size of a thread there, with a grain in between. Used by threads.ts and cloth.ts, so that every pixel belongs to one of them. */
export const GLSL_SHARE = /* glsl */ `
uniform vec2 uTubes; /* pixels in one spacing from which on threads are drawn, 0 = none; metres of cloth they reach */
bool jThreads(float dist, float pitch){ if (uTubes.x <= 0.) return false; float w = pitch / max(1e-7, uPx * dist);
  return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) < smoothstep(uTubes.x, uTubes.x * 1.35, w); }
`
