"use client";

import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { type Base, BASE_COLOR } from "../bases";
import { motion } from "../interact";
import { holoMaterial, holoTime, PALETTE } from "../materials";
import { Callouts, Tag } from "../Overlay";
import type { Callout, Target } from "../types";

/**
 * From gene to protein, as six schematic holograms (not to scale). Each chapter is a separate
 * scene, so the particle swarm flows from one into the next.
 */


const PAIR: Record<Base, Base> = { A: "T", T: "A", G: "C", C: "G", U: "A" };
const AMINO_COLORS = [PALETTE.beam, PALETTE.violet, PALETTE.rose, PALETTE.amber, "#7dffc4", PALETTE.beamHot];

// ------------------------------------------------------------------ helpers

function rng(seed: number) {
  // mulberry32: stable "random" layouts across renders
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function useOwned<T extends { dispose: () => void }>(factory: () => T, deps: unknown[]): T {
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const value = useMemo(factory, deps);
  useEffect(() => () => value.dispose(), [value]);
  return value;
}

/** A blobby closed surface (ribosome subunits, polymerase, protein surface). */
function lumpy(radius: number, amp: number, seed: number, detail = 5) {
  const g = new THREE.IcosahedronGeometry(radius, detail);
  const pos = g.getAttribute("position");
  const v = new THREE.Vector3();
  const r = rng(seed);
  const k = [r() * 6, r() * 6, r() * 6, r() * 6, r() * 6, r() * 6];
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i);
    const n = v.clone().normalize();
    const bump =
      Math.sin(n.x * 3.1 + k[0]) * Math.sin(n.y * 2.7 + k[1]) * Math.sin(n.z * 3.4 + k[2]) +
      0.5 * Math.sin(n.x * 7.3 + k[3]) * Math.sin(n.y * 6.1 + k[4]) * Math.sin(n.z * 6.9 + k[5]);
    v.addScaledVector(n, bump * amp);
    pos.setXYZ(i, v.x, v.y, v.z);
  }
  g.computeVertexNormals();
  return g;
}

function curve(points: [number, number, number][], closed = false) {
  return new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p)), closed, "centripetal");
}

function walk(r: () => number, n: number, radius: number, center: THREE.Vector3, step = 0.35) {
  const pts: THREE.Vector3[] = [];
  let p = center.clone().add(new THREE.Vector3(r() - 0.5, r() - 0.5, r() - 0.5).multiplyScalar(radius));
  for (let i = 0; i < n; i++) {
    pts.push(p.clone());
    const next = p.clone().add(new THREE.Vector3(r() - 0.5, r() - 0.5, r() - 0.5).multiplyScalar(step * 2));
    if (next.distanceTo(center) > radius) next.lerp(center, 0.4);
    p = next;
  }
  return new THREE.CatmullRomCurve3(pts);
}

/** Instanced rods between pairs of points, each with its own colour. */
function Rods({ pairs, colors, radius, material, meshRef }: { pairs: [THREE.Vector3, THREE.Vector3][]; colors: string[]; radius: number; material: THREE.Material; meshRef?: React.RefObject<THREE.InstancedMesh | null> }) {
  const own = useRef<THREE.InstancedMesh>(null);
  const ref = meshRef ?? own;
  useEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const up = new THREE.Vector3(0, 1, 0);
    pairs.forEach(([a, b], i) => {
      const dir = b.clone().sub(a);
      q.setFromUnitVectors(up, dir.clone().normalize());
      m.compose(a.clone().add(b).multiplyScalar(0.5), q, new THREE.Vector3(1, dir.length(), 1));
      mesh.setMatrixAt(i, m);
      mesh.setColorAt(i, new THREE.Color(colors[i]));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [pairs, colors]);
  return (
    <instancedMesh ref={ref} args={[undefined, material, pairs.length]} frustumCulled={false}>
      <cylinderGeometry args={[radius, radius, 1, 6, 1]} />
    </instancedMesh>
  );
}

/** Instanced spheres, each with its own colour. */
function Beads({ points, colors, radius, material, count }: { points: THREE.Vector3[]; colors: string[]; radius: number; material: THREE.Material; count?: number }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  useEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const m = new THREE.Matrix4();
    points.forEach((p, i) => {
      mesh.setMatrixAt(i, m.makeTranslation(p.x, p.y, p.z));
      mesh.setColorAt(i, new THREE.Color(colors[i % colors.length]));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [points, colors]);
  useEffect(() => {
    if (ref.current && count !== undefined) ref.current.count = Math.max(0, Math.min(points.length, count));
  }, [count, points.length]);
  return (
    <instancedMesh ref={ref} args={[undefined, material, points.length]} frustumCulled={false}>
      <sphereGeometry args={[radius, 12, 10]} />
    </instancedMesh>
  );
}

function useSway(amount = 0.4, speed = 0.22) {
  const ref = useRef<THREE.Group>(null);
  useFrame(() => {
    if (ref.current) ref.current.rotation.y = Math.sin(holoTime() * speed) * amount;
  });
  return ref;
}

function useMats() {
  return useMemo(
    () => ({
      cyan: holoMaterial({ color: PALETTE.beam, intensity: 1.8, base: 0.25, fresnel: 1.6 }),
      cyanSoft: holoMaterial({ color: PALETTE.beam, intensity: 0.9, base: 0.06, fresnel: 2.6, opacity: 0.8 }),
      violet: holoMaterial({ color: PALETTE.violet, intensity: 1.7, base: 0.22, fresnel: 1.6 }),
      violetSoft: holoMaterial({ color: PALETTE.violet, intensity: 0.9, base: 0.05, fresnel: 2.4, opacity: 0.85 }),
      rose: holoMaterial({ color: PALETTE.rose, intensity: 1.8, base: 0.25, fresnel: 1.5 }),
      amber: holoMaterial({ color: PALETTE.amber, intensity: 2.2, base: 0.35, fresnel: 1.4 }),
      mint: holoMaterial({ color: BASE_COLOR.U, intensity: 1.9, base: 0.3, fresnel: 1.5 }),
      amberSoft: holoMaterial({ color: PALETTE.amber, intensity: 0.9, base: 0.04, fresnel: 2.6, opacity: 0.7 }),
      hot: holoMaterial({ color: PALETTE.beamHot, intensity: 3, base: 0.8, irid: 0.2 }),
      instanced: holoMaterial({ color: "#ffffff", intensity: 1.9, base: 0.35, fresnel: 1.4 }),
      instancedDim: holoMaterial({ color: "#ffffff", intensity: 1.2, base: 0.25, fresnel: 1.6, opacity: 0.85 }),
    }),
    [],
  );
}

const PARTS: Record<string, { title: string; body: string }> = {
  membrane: { title: "Cell membrane", body: "A lipid bilayer that encloses the cell and controls what enters and leaves it." },
  nucleus: { title: "Nucleus", body: "Holds the chromosomes. Its double membrane is crossed by nuclear pores, through which mRNA leaves for the cytoplasm." },
  nucleolus: { title: "Nucleolus", body: "A dense region inside the nucleus where ribosomal RNA is transcribed and ribosome subunits are assembled." },
  mitochondria: { title: "Mitochondria", body: "Produce most of the cell’s ATP. They carry their own small genome and ribosomes." },
  ribosomes: { title: "Ribosomes", body: "Protein factories made of rRNA and proteins, free in the cytoplasm or bound to the endoplasmic reticulum." },
  er: { title: "Endoplasmic reticulum", body: "A membrane network around the nucleus. Ribosomes on its rough part make proteins that are secreted or placed in membranes." },
  centromere: { title: "Centromere", body: "The constricted region that holds sister chromatids together and where spindle fibres attach during division." },
  locus: { title: "Gene locus", body: "The position of a gene on a chromosome. GENCODE gives the locus of every annotated mouse and human gene." },
  nucleosome: { title: "Nucleosomes", body: "About 147 base pairs of DNA wrapped around eight histone proteins, the first level of DNA packing; it also controls which genes can be read." },
  backbone: { title: "Sugar-phosphate backbone", body: "Alternating deoxyribose sugars and phosphate groups that form each strand’s outside; the bases point inward." },
  basepairs: { title: "Base pairs", body: "Adenine pairs with thymine (two hydrogen bonds) and guanine with cytosine (three). The pairing lets each strand template the other." },
  promoter: { title: "Promoter", body: "A DNA sequence upstream of a gene where RNA polymerase and transcription factors bind to start transcription." },
  exons: { title: "Exons", body: "The parts of a gene that remain in the mature mRNA after splicing; together they carry the protein-coding sequence and untranslated ends." },
  introns: { title: "Introns", body: "Sequences inside a gene that are transcribed but removed from the RNA by the spliceosome before export." },
  polymerase: { title: "RNA polymerase II", body: "The enzyme that transcribes protein-coding genes in eukaryotes. It reads the template strand 3′ to 5′ and builds RNA 5′ to 3′." },
  template: { title: "Template strand", body: "The DNA strand that RNA polymerase reads; the mRNA is complementary to it." },
  coding: { title: "Coding strand", body: "The DNA strand with the same sequence as the mRNA (with T in place of U)." },
  mrna: { title: "Messenger RNA", body: "A single-stranded copy of a gene. RNA uses uracil (U) instead of thymine (T). AGE-X counts mRNA molecules per gene in each cell." },
  cap: { title: "5′ cap", body: "A modified guanine added to the 5′ end of the mRNA; it protects the transcript and helps ribosomes find it." },
  large: { title: "Large ribosomal subunit", body: "In eukaryotes the 60S subunit. Its rRNA forms the peptidyl transferase centre that links amino acids." },
  small: { title: "Small ribosomal subunit", body: "In eukaryotes the 40S subunit. It binds the mRNA and checks codon–anticodon pairing." },
  codons: { title: "Codons", body: "Groups of three mRNA bases. 61 of the 64 codons specify an amino acid; UAA, UAG and UGA mean stop; AUG also means start." },
  trna: { title: "Transfer RNA", body: "An L-shaped RNA about 76 nucleotides long. Its anticodon pairs with a codon and its 3′ end carries the matching amino acid." },
  sites: { title: "A, P and E sites", body: "A new tRNA enters the A (aminoacyl) site, the growing chain sits on the tRNA in the P (peptidyl) site, and the empty tRNA leaves from the E (exit) site." },
  peptide: { title: "Growing peptide chain", body: "Amino acids joined by peptide bonds, emerging through the exit tunnel of the large subunit, N-terminus first." },
  rrna: { title: "Ribosomal RNA", body: "rRNA is the ribosome’s catalytic core: the ribosome is a ribozyme, and its RNA forms each peptide bond." },
  helix: { title: "Alpha helix", body: "A right-handed coil held by hydrogen bonds between backbone groups four residues apart, 3.6 residues per turn." },
  sheet: { title: "Beta sheet", body: "Extended strands lying side by side, linked by backbone hydrogen bonds; here antiparallel." },
  loop: { title: "Loop", body: "Irregular segments that connect helices and strands, often on the surface and often flexible." },
  site: { title: "Active site", body: "A pocket shaped by the fold where a substrate or drug binds. Shown here as an example position." },
  surface: { title: "Molecular surface", body: "The outline a solvent molecule can touch; its shape and charge decide what the protein interacts with." },
  nterm: { title: "N-terminus", body: "The start of the chain, with a free amino group; made first by the ribosome." },
  cterm: { title: "C-terminus", body: "The end of the chain, with a free carboxyl group; made last." },
  chromatid: { title: "Sister chromatid", body: "After DNA replication each chromosome is two identical chromatids joined at the centromere; they separate when the cell divides." },
};

/** Information-panel entry for a labelled part. */
function part(key: string, id = key): Target {
  const p = PARTS[key];
  const [first, ...rest] = p.body.split(/(?<=\.) /);
  return { id: `bio-${id}`, title: p.title, kind: "Cell biology", detail: first, body: rest.join(" ") || undefined };
}

// ------------------------------------------------------------------ 1. cell

function CellChapter() {
  const sway = useSway(0.5, 0.15);
  const m = useMats();
  const parts = useMemo(() => {
    const r = rng(11);
    const chromatin = Array.from({ length: 6 }, () => walk(r, 14, 0.85, new THREE.Vector3(0, 0, 0), 0.28));
    const pores: THREE.Vector3[] = [];
    for (let i = 0; i < 34; i++) {
      const y = 1 - ((i + 0.5) / 34) * 2;
      const rad = Math.sqrt(1 - y * y);
      const t = i * Math.PI * (3 - Math.sqrt(5));
      pores.push(new THREE.Vector3(Math.cos(t) * rad, y, Math.sin(t) * rad).multiplyScalar(1.22));
    }
    const ribosomes: THREE.Vector3[] = [];
    while (ribosomes.length < 360) {
      const p = new THREE.Vector3(r() * 2 - 1, r() * 2 - 1, r() * 2 - 1).multiplyScalar(2.75);
      const d = p.length();
      if (d > 1.5 && d < 2.5) ribosomes.push(p);
    }
    const mito = Array.from({ length: 7 }, (_, i) => {
      const a = (i / 7) * Math.PI * 2 + r();
      const d = 1.75 + r() * 0.5;
      return { pos: new THREE.Vector3(Math.cos(a) * d, (r() - 0.5) * 2.2, Math.sin(a) * d), rot: new THREE.Euler(r() * 3, r() * 3, r() * 3) };
    });
    const er = [1.55, 1.7, 1.85].map((rad, i) => {
      const pts: [number, number, number][] = [];
      for (let k = 0; k < 40; k++) {
        const t = (k / 40) * Math.PI * 2;
        pts.push([Math.cos(t) * (rad + 0.08 * Math.sin(t * 7 + i)), 0.25 * Math.sin(t * 3 + i * 2), Math.sin(t) * (rad + 0.08 * Math.sin(t * 5 + i))]);
      }
      return curve(pts, true);
    });
    return { chromatin, pores, ribosomes, mito, er };
  }, []);
  const poreRef = useRef<THREE.InstancedMesh>(null);
  useEffect(() => {
    const mesh = poreRef.current;
    if (!mesh) return;
    const o = new THREE.Object3D();
    parts.pores.forEach((p, i) => {
      o.position.copy(p);
      o.lookAt(p.clone().multiplyScalar(2));
      o.updateMatrix();
      mesh.setMatrixAt(i, o.matrix);
    });
    mesh.instanceMatrix.needsUpdate = true;
  }, [parts]);
  return (
    <group ref={sway} position={[0, 0.25, 0]}>
      <mesh material={m.violetSoft}>
        <icosahedronGeometry args={[2.7, 6]} />
      </mesh>
      <mesh material={m.cyanSoft}>
        <sphereGeometry args={[1.25, 48, 32]} />
      </mesh>
      <mesh material={m.cyanSoft}>
        <sphereGeometry args={[1.16, 48, 32]} />
      </mesh>
      <instancedMesh ref={poreRef} args={[undefined, m.cyan, parts.pores.length]} frustumCulled={false}>
        <torusGeometry args={[0.07, 0.018, 6, 16]} />
      </instancedMesh>
      <mesh position={[0.3, 0.25, 0.1]} material={m.rose}>
        <icosahedronGeometry args={[0.32, 3]} />
      </mesh>
      {parts.chromatin.map((c, i) => (
        <mesh key={i} material={m.violet}>
          <tubeGeometry args={[c, 120, 0.022, 5, false]} />
        </mesh>
      ))}
      {parts.er.map((c, i) => (
        <mesh key={`er${i}`} material={m.cyanSoft}>
          <tubeGeometry args={[c, 200, 0.03, 5, true]} />
        </mesh>
      ))}
      {parts.mito.map((mm, i) => (
        <mesh key={`m${i}`} position={mm.pos} rotation={mm.rot} material={m.amber}>
          <capsuleGeometry args={[0.15, 0.42, 6, 14]} />
        </mesh>
      ))}
      <Beads points={parts.ribosomes} colors={[PALETTE.beamHot]} radius={0.028} material={m.instanced} />
      <Tag position={[1.95, 2.0, 0]} tone="ghost" info={part("membrane")}>cell membrane</Tag>
      <Tag position={[0, 1.5, 0]} tone="live" info={part("nucleus")}>nucleus (DNA lives here)</Tag>
      <Tag position={[0.35, 0.68, 0.2]} tone="warn" info={part("nucleolus")}>nucleolus (makes rRNA)</Tag>
      <Tag position={[1.3, -1.3, 1.4]} tone="warn" info={part("mitochondria")}>mitochondria</Tag>
      <Tag position={[-1.9, 1.6, 1.0]} tone="valid" info={part("ribosomes")}>ribosomes</Tag>
      <Tag position={[-1.75, -0.35, 0]} tone="live" info={part("er")}>endoplasmic reticulum</Tag>
    </group>
  );
}

// ------------------------------------------------------------------ 2. chromosome

function coilAround(axis: THREE.Curve<THREE.Vector3>, turns: number, radius: number, samples = 420) {
  const frames = axis.computeFrenetFrames(samples, false);
  const pts: THREE.Vector3[] = [];
  for (let i = 0; i <= samples; i++) {
    const t = i / samples;
    const taper = Math.min(1, t * 6, (1 - t) * 6);
    const th = t * turns * Math.PI * 2;
    const p = axis.getPointAt(t);
    const n = frames.normals[i];
    const b = frames.binormals[i];
    pts.push(p.add(n.clone().multiplyScalar(Math.cos(th) * radius * (0.35 + 0.65 * taper))).add(b.clone().multiplyScalar(Math.sin(th) * radius * (0.35 + 0.65 * taper))));
  }
  return new THREE.CatmullRomCurve3(pts);
}

function ChromosomeChapter() {
  const sway = useSway(0.45, 0.2);
  const m = useMats();
  const parts = useMemo(() => {
    const arms: { axis: THREE.CatmullRomCurve3; coil: THREE.CatmullRomCurve3 }[] = [];
    for (const s of [-1, 1]) {
      const up = curve([[s * 0.1, 0.05, 0], [s * 0.42, 0.95, 0.05], [s * 0.5, 1.85, 0]]);
      const down = curve([[s * 0.1, -0.05, 0], [s * 0.45, -1.15, -0.05], [s * 0.58, -2.25, 0]]);
      arms.push({ axis: up, coil: coilAround(up, 26, 0.17) }, { axis: down, coil: coilAround(down, 32, 0.17) });
    }
    // Banding: rings around each arm; one locus glows (a gene of interest).
    const bands: { pos: THREE.Vector3; quat: THREE.Quaternion; hot: boolean }[] = [];
    arms.forEach((arm, ai) => {
      for (let k = 1; k < 6; k++) {
        const t = k / 6;
        const pos = arm.axis.getPointAt(t);
        const tan = arm.axis.getTangentAt(t);
        bands.push({ pos, quat: new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), tan), hot: ai === 3 && k === 3 });
      }
    });
    const locus = arms[3].axis.getPointAt(0.5);
    // From the locus, chromatin unwinds into "beads on a string": DNA wrapped around histones.
    const string = curve([[locus.x, locus.y, locus.z], [1.25, -0.7, 0.5], [1.8, 0.0, 0.6], [2.2, 0.8, 0.3], [2.35, 1.6, 0.2]]);
    const histones = Array.from({ length: 8 }, (_, i) => string.getPointAt(0.18 + (i / 7) * 0.78));
    return { arms, bands, locus, string, histones };
  }, []);
  return (
    <group ref={sway} position={[-0.4, 0.3, 0]}>
      {parts.arms.map((a, i) => (
        <mesh key={i} material={i < 2 ? m.violet : m.cyan}>
          <tubeGeometry args={[a.coil, 900, 0.05, 6, false]} />
        </mesh>
      ))}
      {parts.bands.map((b, i) => (
        <mesh key={`b${i}`} position={b.pos} quaternion={b.quat} material={b.hot ? m.amber : m.violetSoft}>
          <torusGeometry args={[b.hot ? 0.3 : 0.25, b.hot ? 0.05 : 0.018, 8, 40]} />
        </mesh>
      ))}
      <mesh material={m.hot}>
        <sphereGeometry args={[0.14, 20, 14]} />
      </mesh>
      <mesh material={m.cyan}>
        <tubeGeometry args={[parts.string, 200, 0.014, 5, false]} />
      </mesh>
      {parts.histones.map((h, i) => (
        <group key={`h${i}`} position={h}>
          <mesh material={m.rose}>
            <sphereGeometry args={[0.1, 16, 12]} />
          </mesh>
          <mesh rotation={[Math.PI / 2 + i * 0.4, i * 0.7, 0]} material={m.cyan}>
            <torusGeometry args={[0.13, 0.018, 8, 32]} />
          </mesh>
        </group>
      ))}
      <Tag position={[-1.15, 1.7, 0]} tone="ghost" info={part("chromatid", "chromatid-1")}>sister chromatid</Tag>
      <Tag position={[1.2, 1.7, 0]} tone="live" info={part("chromatid", "chromatid-2")}>sister chromatid</Tag>
      <Tag position={[0.55, 0.05, 0]} tone="valid" info={part("centromere")}>centromere</Tag>
      <Tag position={[parts.locus.x + 0.75, parts.locus.y - 0.2, 0]} tone="warn" info={part("locus")}>gene locus</Tag>
      <Tag position={[2.1, 2.0, 0.2]} tone="live" info={part("nucleosome")}>nucleosomes: DNA wound on histones</Tag>
    </group>
  );
}

// ------------------------------------------------------------------ 3. DNA and genes

const GENE = { start: 0.36, end: 0.7, exons: [[0.38, 0.45], [0.5, 0.55], [0.6, 0.68]] as [number, number][] };

function helixStrands(n: number, radius: number, bottom: number, top: number, turns: number, phase: number, bubble?: (t: number) => number) {
  const a: THREE.Vector3[] = [];
  const b: THREE.Vector3[] = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n;
    const y = bottom + t * (top - bottom);
    const r = radius + (bubble ? bubble(t) : 0);
    const th = t * turns * Math.PI * 2;
    a.push(new THREE.Vector3(Math.cos(th) * r, y, Math.sin(th) * r));
    b.push(new THREE.Vector3(Math.cos(th + phase) * r, y, Math.sin(th + phase) * r));
  }
  return [a, b];
}

function sequence(n: number, seed: number) {
  const r = rng(seed);
  const bases: Base[] = ["A", "T", "G", "C"];
  return Array.from({ length: n }, () => bases[Math.floor(r() * 4)]);
}

function DnaChapter() {
  const sway = useSway(0.5, 0.18);
  const m = useMats();
  const parts = useMemo(() => {
    const N = 96;
    const [a, b] = helixStrands(400, 0.72, -2.3, 3.0, 3.2, Math.PI * 0.74);
    const ca = new THREE.CatmullRomCurve3(a);
    const cb = new THREE.CatmullRomCurve3(b);
    const seq = sequence(N, 7);
    const pairs: [THREE.Vector3, THREE.Vector3][] = [];
    const colors: string[] = [];
    for (let i = 0; i < N; i++) {
      const t = (i + 0.5) / N;
      const pa = ca.getPointAt(t);
      const pb = cb.getPointAt(t);
      const mid = pa.clone().add(pb).multiplyScalar(0.5);
      pairs.push([pa, mid], [mid, pb]);
      colors.push(BASE_COLOR[seq[i]], BASE_COLOR[PAIR[seq[i]]]);
    }
    const sub = (c: THREE.CatmullRomCurve3, t0: number, t1: number) => new THREE.CatmullRomCurve3(Array.from({ length: 60 }, (_, k) => c.getPointAt(t0 + ((t1 - t0) * k) / 59)));
    const geneA = sub(ca, GENE.start, GENE.end);
    const geneB = sub(cb, GENE.start, GENE.end);
    const exonRings = GENE.exons.map(([s, e]) => ({ y: -2.3 + ((s + e) / 2) * 5.3, h: (e - s) * 5.3 }));
    const promoterY = -2.3 + (GENE.start - 0.02) * 5.3;
    return { ca, cb, pairs, colors, geneA, geneB, exonRings, promoterY };
  }, []);
  return (
    <group rotation={[0, 0, -0.22]}>
      <group ref={sway}>
        <mesh material={m.cyan}>
          <tubeGeometry args={[parts.ca, 600, 0.055, 6, false]} />
        </mesh>
        <mesh material={m.violet}>
          <tubeGeometry args={[parts.cb, 600, 0.055, 6, false]} />
        </mesh>
        <mesh material={m.amber}>
          <tubeGeometry args={[parts.geneA, 300, 0.085, 6, false]} />
        </mesh>
        <mesh material={m.amber}>
          <tubeGeometry args={[parts.geneB, 300, 0.085, 6, false]} />
        </mesh>
        <Rods pairs={parts.pairs} colors={parts.colors} radius={0.028} material={m.instanced} />
        {parts.exonRings.map((e, i) => (
          <mesh key={i} position={[0, e.y, 0]} material={m.amberSoft}>
            <cylinderGeometry args={[0.98, 0.98, e.h, 48, 1, true]} />
          </mesh>
        ))}
        <mesh position={[0, parts.promoterY, 0]} rotation={[0, 0, 0]} material={m.hot}>
          <torusGeometry args={[1.05, 0.03, 8, 64]} />
        </mesh>
        <mesh position={[1.12, parts.promoterY + 0.22, 0]} material={m.hot}>
          <coneGeometry args={[0.1, 0.3, 12]} />
        </mesh>
        <Tag position={[-1.0, 2.6, 0]} tone="live" info={part("backbone")}>sugar-phosphate backbone</Tag>
        <Tag position={[1.25, -1.6, 0]} tone="valid" info={part("basepairs")}>base pairs: A–T, G–C</Tag>
        <Tag position={[1.7, parts.promoterY - 0.15, 0]} tone="valid" info={part("promoter")}>promoter: transcription starts here</Tag>
        <Tag position={[1.55, parts.exonRings[2].y + 0.1, 0]} tone="warn" info={part("exons")}>gene: exons (kept)</Tag>
        <Tag position={[-1.45, (parts.exonRings[0].y + parts.exonRings[1].y) / 2, 0]} tone="ghost" info={part("introns")}>introns (spliced out)</Tag>
      </group>
    </group>
  );
}

// ------------------------------------------------------------------ 4. transcription

function TranscriptionChapter() {
  const sway = useSway(0.35, 0.2);
  const m = useMats();
  const polymerase = useOwned(() => lumpy(0.95, 0.12, 5, 5), []);
  const parts = useMemo(() => {
    const bubble = (t: number) => 0.5 * Math.exp(-Math.pow((t - 0.5) / 0.07, 2));
    const [a, b] = helixStrands(400, 0.62, -2.4, 3.0, 3.0, Math.PI * 0.74, bubble);
    const ca = new THREE.CatmullRomCurve3(a);
    const cb = new THREE.CatmullRomCurve3(b);
    const seq = sequence(84, 21);
    const pairs: [THREE.Vector3, THREE.Vector3][] = [];
    const colors: string[] = [];
    seq.forEach((base, i) => {
      const t = (i + 0.5) / seq.length;
      const pa = ca.getPointAt(t);
      const pb = cb.getPointAt(t);
      const open = Math.abs(t - 0.5) < 0.11;
      const mid = pa.clone().add(pb).multiplyScalar(0.5);
      if (open) {
        // Unpaired bases point into the bubble.
        pairs.push([pa, pa.clone().lerp(mid, 0.35)], [pb, pb.clone().lerp(mid, 0.35)]);
      } else {
        pairs.push([pa, mid], [mid, pb]);
      }
      colors.push(BASE_COLOR[base], BASE_COLOR[PAIR[base]]);
    });
    const center = ca.getPointAt(0.5).clone().add(cb.getPointAt(0.5)).multiplyScalar(0.5);
    // mRNA leaves the polymerase and loops out toward the cytoplasm.
    const mrna = curve([[center.x + 0.3, center.y + 0.2, center.z + 0.3], [1.2, 0.85, 0.7], [1.9, 0.55, 0.4], [2.3, 1.3, 0.2], [1.9, 2.0, -0.1], [2.3, 2.6, 0]]);
    const rnaSeq = sequence(56, 33).map((x) => (x === "T" ? "U" : x)) as Base[];
    const rnaBases: [THREE.Vector3, THREE.Vector3][] = [];
    const rnaColors: string[] = [];
    const frames = mrna.computeFrenetFrames(rnaSeq.length, false);
    rnaSeq.forEach((base, i) => {
      const t = (i + 0.5) / rnaSeq.length;
      const p = mrna.getPointAt(t);
      rnaBases.push([p, p.clone().addScaledVector(frames.normals[i], 0.2)]);
      rnaColors.push(BASE_COLOR[base]);
    });
    return { ca, cb, pairs, colors, center, mrna, rnaBases, rnaColors, cap: mrna.getPointAt(1) };
  }, []);
  // The transcript grows out of the polymerase, then the cycle restarts.
  const rnaMesh = useRef<THREE.Mesh>(null);
  const baseRef = useRef<THREE.InstancedMesh>(null);
  const capRef = useRef<THREE.Mesh>(null);
  const capLabel = useRef<THREE.Group>(null);
  useFrame(() => {
    const t = motion.scale ? (holoTime() % 8) / 6.5 : 1;
    const grown = Math.min(1, 0.2 + t * 0.8);
    const mesh = rnaMesh.current;
    if (mesh) {
      const count = (mesh.geometry.index?.count ?? 0) * grown;
      mesh.geometry.setDrawRange(0, Math.floor(count / 3) * 3);
    }
    if (baseRef.current) baseRef.current.count = Math.ceil(parts.rnaBases.length * grown);
    // The 5′ end is made first, so the cap leads the growing transcript away from the polymerase.
    const tip = parts.mrna.getPointAt(grown);
    capRef.current?.position.copy(tip);
    capLabel.current?.position.set(tip.x + 0.05, tip.y + 0.3, tip.z);
  });
  return (
    <group ref={sway}>
      <mesh material={m.cyan}>
        <tubeGeometry args={[parts.ca, 600, 0.05, 6, false]} />
      </mesh>
      <mesh material={m.violet}>
        <tubeGeometry args={[parts.cb, 600, 0.05, 6, false]} />
      </mesh>
      <Rods pairs={parts.pairs} colors={parts.colors} radius={0.026} material={m.instanced} />
      <mesh position={parts.center} geometry={polymerase} material={m.violetSoft} />
      <mesh ref={rnaMesh} material={m.mint}>
        <tubeGeometry args={[parts.mrna, 400, 0.05, 6, false]} />
      </mesh>
      <Rods meshRef={baseRef} pairs={parts.rnaBases} colors={parts.rnaColors} radius={0.026} material={m.instanced} />
      <mesh ref={capRef} position={parts.cap} material={m.amber}>
        <sphereGeometry args={[0.1, 16, 12]} />
      </mesh>
      <Tag position={[parts.center.x - 1.45, parts.center.y + 0.15, 0]} tone="ghost" info={part("polymerase")}>RNA polymerase II</Tag>
      <Tag position={[-0.95, -1.7, 0]} tone="live" info={part("template")}>template strand</Tag>
      <Tag position={[-0.9, 2.5, 0]} tone="ghost" info={part("coding")}>coding strand</Tag>
      <Tag position={[2.1, 0.2, 0.4]} tone="valid" info={part("mrna")}>mRNA: U replaces T</Tag>
      <group ref={capLabel} position={[parts.cap.x, parts.cap.y + 0.3, parts.cap.z]}>
        <Tag position={[0, 0, 0]} tone="warn" info={part("cap")}>5′ cap</Tag>
      </group>
    </group>
  );
}

// ------------------------------------------------------------------ 5. translation

function trna(anchor: THREE.Vector3, lean = 0) {
  // L-shaped tRNA: anticodon arm up from the codon, acceptor arm across to the amino acid.
  const elbow = anchor.clone().add(new THREE.Vector3(lean * 0.1, 0.62, 0));
  const acceptor = elbow.clone().add(new THREE.Vector3(0.32, 0.22, 0.08));
  return { anchor, elbow, acceptor };
}

function TranslationChapter() {
  const sway = useSway(0.4, 0.2);
  const m = useMats();
  const small = useOwned(() => lumpy(1, 0.1, 17, 5), []);
  const large = useOwned(() => lumpy(1, 0.12, 29, 5), []);
  const parts = useMemo(() => {
    const y = -0.62;
    const mrna = curve([[-2.7, y - 0.12, 0.1], [-1.4, y + 0.05, 0], [0, y, 0], [1.4, y - 0.05, 0], [2.7, y + 0.12, -0.1]]);
    const codonBases: [THREE.Vector3, THREE.Vector3][] = [];
    const codonColors: string[] = [];
    const seq = sequence(48, 41).map((x) => (x === "T" ? "U" : x)) as Base[];
    seq.forEach((base, i) => {
      const t = (i + 0.5 + Math.floor(i / 3) * 0.35) / (seq.length + 16 * 0.35);
      const p = mrna.getPointAt(t);
      codonBases.push([p, p.clone().add(new THREE.Vector3(0, 0.16, 0))]);
      codonColors.push(BASE_COLOR[base]);
    });
    const sites = [-0.55, 0, 0.55].map((x) => trna(new THREE.Vector3(x, y + 0.18, 0.05), x));
    const r = rng(77);
    const rrna = Array.from({ length: 5 }, () => walk(r, 12, 0.75, new THREE.Vector3(0, 0.4, 0), 0.25));
    const peptide = curve([[0.0, 0.25, 0.1], [-0.15, 0.85, 0.2], [-0.5, 1.35, 0.35], [-0.35, 1.85, 0.5], [-0.8, 2.25, 0.4], [-0.6, 2.65, 0.2]]);
    const residues = Array.from({ length: 16 }, (_, i) => peptide.getPointAt(i / 15));
    return { mrna, codonBases, codonColors, sites, rrna, peptide, residues };
  }, []);
  const incoming = useRef<THREE.Group>(null);
  const leaving = useRef<THREE.Group>(null);
  const beadsRef = useRef<THREE.Group>(null);
  useFrame(() => {
    const cycle = motion.scale ? (holoTime() % 6) / 6 : 1;
    const ease = 1 - Math.pow(1 - Math.min(1, cycle * 1.4), 3);
    if (incoming.current) incoming.current.position.set(THREE.MathUtils.lerp(2.2, 0.55, ease), THREE.MathUtils.lerp(1.7, 0, ease), THREE.MathUtils.lerp(1.2, 0, ease));
    if (leaving.current) {
      leaving.current.position.set(THREE.MathUtils.lerp(-0.55, -2.3, cycle), THREE.MathUtils.lerp(0, 1.5, cycle), THREE.MathUtils.lerp(0, -0.8, cycle));
      leaving.current.visible = cycle < 0.9;
    }
    // One more residue joins the chain every cycle.
    const residues = motion.scale ? 6 + Math.floor((holoTime() / 6) % 10) : 16;
    if (beadsRef.current) beadsRef.current.children.forEach((c, i) => (c.visible = i < residues));
  });
  const trnaGeom = (t: ReturnType<typeof trna>) => curve([[t.anchor.x, t.anchor.y, t.anchor.z], [t.elbow.x, t.elbow.y, t.elbow.z], [t.acceptor.x, t.acceptor.y, t.acceptor.z]]);
  return (
    <group ref={sway}>
      <mesh material={m.mint}>
        <tubeGeometry args={[parts.mrna, 300, 0.045, 6, false]} />
      </mesh>
      <Rods pairs={parts.codonBases} colors={parts.codonColors} radius={0.024} material={m.instanced} />
      <mesh position={[0, -1.02, 0]} scale={[1.3, 0.5, 0.9]} geometry={small} material={m.cyanSoft} />
      <mesh position={[0, 0.38, 0]} scale={[1.5, 1.0, 1.1]} geometry={large} material={m.violetSoft} />
      {parts.rrna.map((c, i) => (
        <mesh key={i} material={m.rose}>
          <tubeGeometry args={[c, 120, 0.02, 5, false]} />
        </mesh>
      ))}
      {parts.sites.map((t, i) => (
        <group key={i} visible={i !== 0}>
          <mesh material={m.amber}>
            <tubeGeometry args={[trnaGeom(t), 60, 0.06, 6, false]} />
          </mesh>
          {i === 1 ? null : (
            <mesh position={t.acceptor} material={m.hot}>
              <sphereGeometry args={[0.09, 14, 10]} />
            </mesh>
          )}
        </group>
      ))}
      <group ref={leaving}>
        <mesh material={m.amber}>
          <tubeGeometry args={[trnaGeom(trna(new THREE.Vector3(0, -0.44, 0.05))), 60, 0.06, 6, false]} />
        </mesh>
      </group>
      <group ref={incoming}>
        <mesh material={m.amber}>
          <tubeGeometry args={[trnaGeom(trna(new THREE.Vector3(0, -0.44, 0.05))), 60, 0.06, 6, false]} />
        </mesh>
        <mesh position={trna(new THREE.Vector3(0, -0.44, 0.05)).acceptor} material={m.hot}>
          <sphereGeometry args={[0.09, 14, 10]} />
        </mesh>
      </group>
      <mesh material={m.cyan}>
        <tubeGeometry args={[parts.peptide, 200, 0.025, 5, false]} />
      </mesh>
      <group ref={beadsRef}>
        {parts.residues.map((p, i) => (
          <mesh key={i} position={p} material={i % 3 === 0 ? m.rose : i % 3 === 1 ? m.cyan : m.amber}>
            <sphereGeometry args={[0.085, 12, 10]} />
          </mesh>
        ))}
      </group>
      <Tag position={[0, 1.6, 0]} tone="ghost" info={part("large")}>large subunit (rRNA + proteins)</Tag>
      <Tag position={[0, -1.65, 0]} tone="live" info={part("small")}>small subunit</Tag>
      <Tag position={[1.9, -1.05, 0]} tone="valid" info={part("codons")}>mRNA codons: 3 bases each</Tag>
      <Tag position={[1.45, 2.05, 0.8]} tone="warn" info={part("trna")}>tRNA brings an amino acid</Tag>
      <Tag position={[-0.95, 0.05, 0.5]} tone="warn" info={part("sites")}>E P A sites</Tag>
      <Tag position={[0.45, 2.75, 0.2]} tone="live" info={part("peptide")}>growing peptide chain</Tag>
      <Tag position={[-1.45, 0.85, 0]} tone="valid" info={part("rrna")}>rRNA joins amino acids</Tag>
    </group>
  );
}

// ------------------------------------------------------------------ 6. protein

function ProteinChapter() {
  const sway = useSway(0.6, 0.16);
  const m = useMats();
  const surface = useOwned(() => lumpy(1, 0.08, 53, 5), []);
  const parts = useMemo(() => {
    // Four antiparallel helices in a bundle.
    const corners: [number, number][] = [[-0.5, -0.45], [0.5, -0.45], [0.5, 0.45], [-0.5, 0.45]];
    const helices = corners.map(([x, z], i) => {
      const up = i % 2 === 0;
      const pts: THREE.Vector3[] = [];
      for (let k = 0; k <= 160; k++) {
        const t = k / 160;
        const y = (up ? -0.9 : 1.2) + (up ? 1 : -1) * t * 2.1;
        const th = t * 5.5 * Math.PI * 2;
        pts.push(new THREE.Vector3(x + Math.cos(th) * 0.2, y, z + Math.sin(th) * 0.2));
      }
      return new THREE.CatmullRomCurve3(pts);
    });
    const loops: THREE.CatmullRomCurve3[] = [];
    for (let i = 0; i < 3; i++) {
      const a = helices[i].getPointAt(1);
      const b = helices[i + 1].getPointAt(0);
      const mid = a.clone().add(b).multiplyScalar(0.5);
      mid.y += a.y > 0 ? 0.45 : -0.45;
      mid.multiply(new THREE.Vector3(1.3, 1, 1.3));
      loops.push(new THREE.CatmullRomCurve3([a, mid, b]));
    }
    // A three-stranded antiparallel beta sheet below the bundle.
    const strands = [0, 1, 2].map((i) => ({ z: -0.42 + i * 0.42, dir: i % 2 === 0 ? 1 : -1 }));
    const sheetY = -1.75;
    const first = helices[0].getPointAt(0);
    loops.push(new THREE.CatmullRomCurve3([new THREE.Vector3(0.75, sheetY, strands[2].z), new THREE.Vector3(0.2, -1.3, 0.6), first]));
    loops.push(new THREE.CatmullRomCurve3([new THREE.Vector3(0.75, sheetY, strands[0].z), new THREE.Vector3(1.0, sheetY, -0.21), new THREE.Vector3(0.75, sheetY, strands[1].z)]));
    loops.push(new THREE.CatmullRomCurve3([new THREE.Vector3(-0.75, sheetY, strands[1].z), new THREE.Vector3(-1.0, sheetY, 0.21), new THREE.Vector3(-0.75, sheetY, strands[2].z)]));
    const nTerm = new THREE.Vector3(-1.2, -2.1, strands[0].z);
    loops.push(new THREE.CatmullRomCurve3([nTerm, new THREE.Vector3(-1.0, -1.9, strands[0].z), new THREE.Vector3(-0.75, sheetY, strands[0].z)]));
    const cTerm = helices[3].getPointAt(1).clone().add(new THREE.Vector3(-0.5, 0.5, 0.3));
    loops.push(new THREE.CatmullRomCurve3([helices[3].getPointAt(1), cTerm]));
    return { helices, loops, strands, sheetY, nTerm, cTerm };
  }, []);
  const site = useRef<THREE.Mesh>(null);
  useFrame(() => {
    if (site.current) site.current.scale.setScalar(1 + 0.25 * Math.sin(holoTime() * 3) * Math.min(1, motion.scale));
  });
  return (
    <group ref={sway} position={[0, 0.35, 0]}>
      {parts.helices.map((h, i) => (
        <mesh key={i} material={i % 2 ? m.violet : m.rose}>
          <tubeGeometry args={[h, 500, 0.075, 8, false]} />
        </mesh>
      ))}
      {parts.loops.map((l, i) => (
        <mesh key={`l${i}`} material={m.cyan}>
          <tubeGeometry args={[l, 80, 0.035, 6, false]} />
        </mesh>
      ))}
      {parts.strands.map((s, i) => (
        <group key={`s${i}`} position={[0, parts.sheetY, s.z]} rotation={[0, s.dir > 0 ? 0 : Math.PI, 0]}>
          <mesh position={[-0.1, 0, 0]} material={m.amber}>
            <boxGeometry args={[1.3, 0.05, 0.22]} />
          </mesh>
          <mesh position={[0.68, 0, 0]} rotation={[0, 0, -Math.PI / 2]} scale={[1, 1, 0.3]} material={m.amber}>
            <coneGeometry args={[0.2, 0.32, 3]} />
          </mesh>
        </group>
      ))}
      <mesh position={[0, -0.25, 0]} scale={[1.75, 2.0, 1.55]} geometry={surface} material={m.cyanSoft} />
      <mesh ref={site} position={[0.95, 0.35, 0.85]} material={m.hot}>
        <sphereGeometry args={[0.12, 16, 12]} />
      </mesh>
      <Tag position={[-1.1, 1.55, 0]} tone="ghost" info={part("helix")}>alpha helices</Tag>
      <Tag position={[1.55, parts.sheetY, 0]} tone="warn" info={part("sheet")}>beta sheet</Tag>
      <Tag position={[1.25, 0.95, 0.4]} tone="live" info={part("loop")}>loop</Tag>
      <Tag position={[1.65, 0.35, 0.85]} tone="valid" info={part("site")}>active site</Tag>
      <Tag position={[-1.85, -1.15, 0]} tone="live" info={part("surface")}>molecular surface</Tag>
      <Tag position={[parts.nTerm.x - 0.2, parts.nTerm.y - 0.15, parts.nTerm.z]} tone="ghost" info={part("nterm")}>N-terminus</Tag>
      <Tag position={[parts.cTerm.x - 0.1, parts.cTerm.y + 0.2, parts.cTerm.z]} tone="ghost" info={part("cterm")}>C-terminus</Tag>
    </group>
  );
}

// ------------------------------------------------------------------ scene

export const CHAPTER_COUNT = 6;

export function DogmaScene({ chapter, callouts }: { chapter: number; callouts: Callout[] }) {
  const content = [<CellChapter key="cell" />, <ChromosomeChapter key="chr" />, <DnaChapter key="dna" />, <TranscriptionChapter key="tx" />, <TranslationChapter key="tl" />, <ProteinChapter key="protein" />][
    Math.max(0, Math.min(CHAPTER_COUNT - 1, chapter))
  ];
  return (
    <group>
      {content}
      <Callouts items={callouts} />
    </group>
  );
}
