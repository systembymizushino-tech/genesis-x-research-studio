// Plate-role colours shared by the lab page and its hologram. Validated as a categorical set on the dark
// chart surface (OKLCH lightness 0.48-0.67, colour-blind separation >= 8): first group, second group, no-RT,
// positive control. The no-template control is drawn as an outline, so it is told apart by shape, not hue.
export const LAB_COLORS = { g0: "#1ba6b8", g1: "#d55181", no_rt: "#9085e9", positive: "#c98500", ntc: "#8ea6c2", mix: "#d9fdff" } as const;
