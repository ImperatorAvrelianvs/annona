// Pure visual encoding, independent of the simulator or animation clock.
// q is kilotonnes per planning period; fixed scale across every mode and frame.
export const FLOW_SCALE_KT = 350;
export const FLOW_LEGEND_KT = Object.freeze([1, 10, 50, 100, 200, 350]);
export const DEFAULT_THRESHOLD_KT = 1;
export const MAX_STROKE_PX = 2.4;
export const PARTICLE_SPEED_PX_S = 26; // illustrative, NOT physical transit speed
export function flowStyle(q, threshold = DEFAULT_THRESHOLD_KT) {
  if (!Number.isFinite(q) || q < 0 || !Number.isFinite(threshold) || threshold < 0)
    throw new RangeError('Flow and threshold must be finite and nonnegative');
  if (q === 0 || q < threshold) return null;
  const t = Math.log1p(Math.min(q, FLOW_SCALE_KT)) / Math.log1p(FLOW_SCALE_KT);
  const mix = (a, b) => Math.round(a + (b-a)*t);
  return Object.freeze({
    intensity: t,
    stroke: `rgb(${mix(132, 255)},${mix(83, 207)},${mix(42, 89)})`,
    opacity: 0.32 + 0.64*t,
    widthPx: 0.75 + 1.65*t, // <= 2.4 CSS px, regardless of zoom or shipment size
    haloOpacity: 0.22*t*t,
    particleSpacingPx: 125 - 85*t,
    particleSpeedPxS: PARTICLE_SPEED_PX_S,
    saturated: q > FLOW_SCALE_KT,
  });
}
