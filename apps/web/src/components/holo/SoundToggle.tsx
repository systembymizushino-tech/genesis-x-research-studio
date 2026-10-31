"use client";

import { useEffect } from "react";

import { sound } from "./audio";
import { useHolo } from "./store";

/** Opt-in sound. Browsers only allow audio after a click, so a saved "on" waits for the first one. */
export function SoundToggle() {
  const on = useHolo((s) => s.sound);
  const setSound = useHolo((s) => s.setSound);

  useEffect(() => {
    let saved = false;
    try {
      saved = window.localStorage.getItem("gx-holo-sound") === "on";
    } catch {
      // Storage unavailable: stay off.
    }
    if (!saved) return;
    const resume = () => {
      if (sound.enable()) useHolo.setState({ sound: true });
    };
    window.addEventListener("pointerdown", resume, { once: true });
    return () => window.removeEventListener("pointerdown", resume);
  }, []);

  return (
    <button
      type="button"
      className={`sound${on ? " on" : ""}`}
      aria-pressed={on}
      onClick={() => {
        if (on) {
          sound.disable();
          setSound(false);
        } else if (sound.enable()) {
          setSound(true);
        }
      }}
    >
      <svg viewBox="0 0 20 20" aria-hidden>
        <path d="M3 8h3l4-3v10l-4-3H3z" />
        {on ? <path d="M13 7c1.3 1.6 1.3 4.4 0 6M15.5 5c2.4 2.8 2.4 7.2 0 10" /> : <path d="M13 8l4 4M17 8l-4 4" />}
      </svg>
      {on ? "Sound on" : "Sound off"}
    </button>
  );
}
