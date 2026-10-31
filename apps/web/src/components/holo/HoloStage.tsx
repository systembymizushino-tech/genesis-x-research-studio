"use client";

import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { Component, type ReactNode, useEffect, useRef, useState } from "react";

import { savedQuality, useHolo } from "./store";

const HoloCanvas = dynamic(() => import("./HoloCanvas"), { ssr: false });

class Guard extends Component<{ children: ReactNode; onError: () => void }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidCatch() {
    this.props.onError();
  }
  render() {
    return this.state.failed ? null : this.props.children;
  }
}

function webglAvailable() {
  try {
    const canvas = document.createElement("canvas");
    return Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  } catch {
    return false;
  }
}

/** Fixed full-viewport projection behind the page. Fades back as the reader scrolls into the panels. */
export function HoloStage() {
  const router = useRouter();
  const setNavigate = useHolo((s) => s.setNavigate);
  const setWebgl = useHolo((s) => s.setWebgl);
  const webgl = useHolo((s) => s.webgl);
  const [supported, setSupported] = useState<boolean | null>(null);
  const layer = useRef<HTMLDivElement>(null);

  useEffect(() => setNavigate((href) => router.push(href)), [router, setNavigate]);

  useEffect(() => {
    useHolo.setState({ quality: savedQuality() });
  }, []);

  useEffect(() => {
    const ok = webglAvailable();
    setSupported(ok);
    if (!ok) setWebgl("failed");
  }, [setWebgl]);

  useEffect(() => {
    const onScroll = () => {
      const el = layer.current;
      if (!el) return;
      const fade = Math.min(1, window.scrollY / (window.innerHeight * 0.75));
      el.style.opacity = String(1 - fade * 0.72);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <div ref={layer} className={`holo-layer${webgl === "failed" ? " holo-layer-fallback" : ""}`}>
      {supported ? (
        <Guard onError={() => setWebgl("failed")}>
          <HoloCanvas />
        </Guard>
      ) : null}
    </div>
  );
}
