"use client";

import { useEffect, useState } from "react";

const GLYPHS = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%&*+=<>/";

/**
 * Page titles decode like a signal locking on: characters cycle through glyphs and settle left to
 * right. Renders the final text on the server and for visitors who prefer reduced motion.
 */
export function DecodeText({ text }: { text: string }) {
  const [shown, setShown] = useState(text);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let frame = 0;
    const total = 26;
    const timer = window.setInterval(() => {
      frame++;
      const settled = Math.floor((frame / total) * text.length);
      setShown(
        text
          .split("")
          .map((ch, i) => (ch === " " || i < settled ? ch : GLYPHS[Math.floor(Math.random() * GLYPHS.length)]))
          .join(""),
      );
      if (frame >= total) {
        window.clearInterval(timer);
        setShown(text);
      }
    }, 38);
    return () => window.clearInterval(timer);
  }, [text]);
  // Words never break internally (e.g. at the hyphen in GENESIS-X). Screen readers get the plain text.
  const words = shown.split(" ");
  return (
    <>
      <span className="sr-only">{text}</span>
      <span aria-hidden>
        {words.map((word, i) => (
          <span key={i}>
            <span className="nobr">{word}</span>
            {i < words.length - 1 ? " " : null}
          </span>
        ))}
      </span>
    </>
  );
}
