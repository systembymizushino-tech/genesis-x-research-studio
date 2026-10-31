"use client";

import { create } from "zustand";

import type { HoverInfo, SceneSpec } from "./types";

export type Quality = "cinematic" | "ultra" | "high" | "eco";

const QUALITY_KEY = "gx-holo-quality";

export function savedQuality(): Quality {
  try {
    const saved = window.localStorage.getItem(QUALITY_KEY);
    if (saved === "cinematic" || saved === "ultra" || saved === "high" || saved === "eco") return saved;
  } catch {
    // Storage can be unavailable (private windows, blocked site data); fall back to the default.
  }
  return "cinematic";
}

interface HoloState {
  spec: SceneSpec | null;
  specKey: string;
  quality: Quality;
  hover: HoverInfo | null;
  highlight: string | null;
  webgl: "pending" | "ok" | "failed";
  fps: number;
  sound: boolean;
  setFps: (fps: number) => void;
  setSound: (on: boolean) => void;
  navigate: (href: string) => void;
  setSpec: (spec: SceneSpec, key: string) => void;
  setQuality: (quality: Quality) => void;
  setHover: (hover: HoverInfo | null) => void;
  setHighlight: (id: string | null) => void;
  setWebgl: (state: "ok" | "failed") => void;
  setNavigate: (fn: (href: string) => void) => void;
}

export const useHolo = create<HoloState>((set) => ({
  spec: null,
  specKey: "",
  quality: "cinematic", // the saved choice is applied after hydration (see HoloStage)
  fps: 0,
  sound: false,
  setFps: (fps) => set({ fps }),
  setSound: (sound) => {
    try {
      window.localStorage.setItem("gx-holo-sound", sound ? "on" : "off");
    } catch {
      // Not persisted.
    }
    set({ sound });
  },
  hover: null,
  highlight: null,
  webgl: "pending",
  navigate: () => undefined,
  setSpec: (spec, specKey) => set((s) => (s.specKey === specKey ? s : { spec, specKey, hover: null })),
  setQuality: (quality) => {
    try {
      window.localStorage.setItem(QUALITY_KEY, quality);
    } catch {
      // Not persisted; the choice still applies for this visit.
    }
    set({ quality });
  },
  setHover: (hover) => set({ hover }),
  setHighlight: (highlight) => set({ highlight }),
  setWebgl: (webgl) => set({ webgl }),
  setNavigate: (navigate) => set({ navigate }),
}));
