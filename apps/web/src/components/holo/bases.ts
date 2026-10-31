// Nucleotide colours shared by the 3D scenes and the page legend (kept free of three.js imports).
export const BASE_COLOR = { A: "#63f5ff", T: "#ff8ae2", G: "#a08cff", C: "#ffc76e", U: "#7dffc4" } as const;
export type Base = keyof typeof BASE_COLOR;
