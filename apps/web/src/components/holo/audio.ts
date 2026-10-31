"use client";

/**
 * Optional sound, synthesised with Web Audio (no files): a low projector hum, a sweep when a
 * new projection assembles and a short tick on hover. Off until the visitor turns it on.
 */

let ctx: AudioContext | null = null;
let master: GainNode | null = null;
let hum: { stop: () => void } | null = null;
let enabled = false;
let lastTick = 0;

function context() {
  if (!ctx) {
    const Ctor = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!Ctor) return null;
    ctx = new Ctor();
    master = ctx.createGain();
    master.gain.value = 0.9;
    master.connect(ctx.destination);
  }
  return ctx;
}

function startHum(ac: AudioContext) {
  const out = ac.createGain();
  out.gain.value = 0;
  out.gain.linearRampToValueAtTime(0.05, ac.currentTime + 1.5);
  const filter = ac.createBiquadFilter();
  filter.type = "lowpass";
  filter.frequency.value = 260;
  filter.Q.value = 6;
  const a = ac.createOscillator();
  a.type = "sawtooth";
  a.frequency.value = 55;
  const b = ac.createOscillator();
  b.type = "sine";
  b.frequency.value = 110.4;
  const lfo = ac.createOscillator();
  lfo.frequency.value = 0.18;
  const lfoGain = ac.createGain();
  lfoGain.gain.value = 90;
  lfo.connect(lfoGain).connect(filter.frequency);
  a.connect(filter);
  b.connect(filter);
  filter.connect(out).connect(master!);
  a.start();
  b.start();
  lfo.start();
  return {
    stop: () => {
      const t = ac.currentTime;
      out.gain.cancelScheduledValues(t);
      out.gain.setValueAtTime(out.gain.value, t);
      out.gain.linearRampToValueAtTime(0, t + 0.6);
      [a, b, lfo].forEach((o) => o.stop(t + 0.7));
    },
  };
}

export const sound = {
  get on() {
    return enabled;
  },
  /** Must be called from a user gesture (browsers block audio otherwise). */
  enable() {
    const ac = context();
    if (!ac) return false;
    void ac.resume();
    enabled = true;
    if (!hum) hum = startHum(ac);
    return true;
  },
  disable() {
    enabled = false;
    hum?.stop();
    hum = null;
  },
  /** Rising filtered-noise sweep while particles assemble. */
  transition() {
    if (!enabled || !ctx) return;
    const ac = ctx;
    const length = Math.floor(ac.sampleRate * 1.6);
    const buffer = ac.createBuffer(1, length, ac.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < length; i++) data[i] = Math.random() * 2 - 1;
    const src = ac.createBufferSource();
    src.buffer = buffer;
    const band = ac.createBiquadFilter();
    band.type = "bandpass";
    band.Q.value = 8;
    const t = ac.currentTime;
    band.frequency.setValueAtTime(180, t);
    band.frequency.exponentialRampToValueAtTime(2600, t + 1.4);
    const gain = ac.createGain();
    gain.gain.setValueAtTime(0, t);
    gain.gain.linearRampToValueAtTime(0.09, t + 0.5);
    gain.gain.linearRampToValueAtTime(0, t + 1.55);
    src.connect(band).connect(gain).connect(master!);
    src.start(t);
    // A soft chime as the hologram lands.
    const chime = ac.createOscillator();
    chime.type = "sine";
    chime.frequency.setValueAtTime(660, t + 1.5);
    chime.frequency.exponentialRampToValueAtTime(990, t + 1.9);
    const cg = ac.createGain();
    cg.gain.setValueAtTime(0, t + 1.5);
    cg.gain.linearRampToValueAtTime(0.035, t + 1.55);
    cg.gain.exponentialRampToValueAtTime(0.0001, t + 2.4);
    chime.connect(cg).connect(master!);
    chime.start(t + 1.5);
    chime.stop(t + 2.5);
  },
  /** Short tick when the reticle locks on. */
  tick() {
    if (!enabled || !ctx) return;
    const now = performance.now();
    if (now - lastTick < 80) return;
    lastTick = now;
    const ac = ctx;
    const t = ac.currentTime;
    const o = ac.createOscillator();
    o.type = "triangle";
    o.frequency.setValueAtTime(1200, t);
    o.frequency.exponentialRampToValueAtTime(1800, t + 0.05);
    const g = ac.createGain();
    g.gain.setValueAtTime(0.025, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.08);
    o.connect(g).connect(master!);
    o.start(t);
    o.stop(t + 0.1);
  },
};
