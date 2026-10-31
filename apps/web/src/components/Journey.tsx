"use client";

import { useEffect, useState } from "react";

import { Projection } from "@/components/holo/Projection";
import { BASE_COLOR } from "@/components/holo/bases";
import type { Callout } from "@/components/holo/types";
import { leftColumn } from "@/lib/projection";

export interface Chapter {
  id: string;
  title: string;
  body: string;
  platform: string;
  readings: { value: string; label: string }[];
  bases?: ("A" | "T" | "G" | "C" | "U")[];
}

const DWELL_MS = 12000;

/** The gene-to-protein tour: plays on its own, or step through it. Each step re-projects the hologram. */
export function Journey({ chapters }: { chapters: Chapter[] }) {
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [started, setStarted] = useState(0);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) setPlaying(false);
  }, []);

  useEffect(() => {
    setStarted(Date.now());
    if (!playing) return;
    const timer = window.setTimeout(() => setIndex((i) => (i + 1) % chapters.length), DWELL_MS);
    return () => window.clearTimeout(timer);
  }, [index, playing, chapters.length]);

  const chapter = chapters[index];
  const callouts: Callout[] = leftColumn(
    chapter.readings.map((r, i) => ({ id: `${chapter.id}-${i}`, ...r, tone: i === 0 ? "live" : "valid" })),
    -2.4,
    1.6,
    1.6,
  );
  const go = (i: number) => setIndex((i + chapters.length) % chapters.length);

  return (
    <div className="journey">
      <Projection spec={{ scene: "dogma", chapter: index, callouts }} />
      <ol className="journey-steps" aria-label="Chapters">
        {chapters.map((c, i) => (
          <li key={c.id}>
            <button type="button" className={i === index ? "on" : undefined} aria-current={i === index ? "step" : undefined} onClick={() => go(i)}>
              <span className="step-n">{i + 1}</span>
              <span className="step-t">{c.title}</span>
            </button>
          </li>
        ))}
      </ol>
      <div className="journey-card" aria-live="polite">
        <h2>{chapter.title}</h2>
        <p>{chapter.body}</p>
        {chapter.bases ? (
          <p className="bases" aria-label="Base colours">
            {chapter.bases.map((b) => (
              <span key={b}>
                <i style={{ background: BASE_COLOR[b] }} />
                {b}
              </span>
            ))}
          </p>
        ) : null}
        <p className="journey-platform">{chapter.platform}</p>
        <dl className="readings">
          {chapter.readings.map((r) => (
            <div key={r.label}>
              <dt>{r.label}</dt>
              <dd>{r.value}</dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="journey-controls">
        <button type="button" className="btn" onClick={() => go(index - 1)}>Previous</button>
        <button type="button" className="btn" onClick={() => setPlaying((p) => !p)} aria-pressed={playing}>
          {playing ? "Pause tour" : "Play tour"}
        </button>
        <button type="button" className="btn" onClick={() => go(index + 1)}>Next</button>
        {playing ? <span key={`${index}-${started}`} className="journey-timer" style={{ animationDuration: `${DWELL_MS}ms` }} aria-hidden /> : null}
      </div>
    </div>
  );
}
