// Developmental-stage labels in months, as data.compatibility harmonises them ("18 month-old stage" and
// "18-month-old stage" are the same stage; "and over" keeps an open upper bound).
const UNIT: Record<string, number> = { day: 1 / 30.4375, week: 7 / 30.4375, month: 1, year: 12 };

export function stageMonths(label: string): number | null {
  const m = /(\d+(?:\.\d+)?)\s*-?\s*(day|week|month|year)s?/i.exec(label);
  return m ? Math.round(parseFloat(m[1]) * UNIT[m[2].toLowerCase()] * 100) / 100 : null;
}

export function stageShort(label: string): string {
  const months = stageMonths(label);
  if (months === null) return label;
  return `${months}${/and over|or older|\+/i.test(label) ? "+" : ""} months`;
}

export function byStage(a: string, b: string): number {
  return (stageMonths(a) ?? 1e9) - (stageMonths(b) ?? 1e9) || a.localeCompare(b);
}

/** Mix two #rrggbb colours; t = 0 gives a, t = 1 gives b. */
export function mix(a: string, b: string, t: number): string {
  const p = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const [x, y] = [p(a), p(b)];
  return `#${x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("")}`;
}
