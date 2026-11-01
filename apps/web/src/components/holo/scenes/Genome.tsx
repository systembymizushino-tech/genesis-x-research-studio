"use client";

import { Html } from "@react-three/drei";
import { type ThreeEvent, useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";

import { sound } from "../audio";
import { motion, selectStandIn, selectTarget, useInteract } from "../interact";
import { holoMaterial, holoTime, PALETTE, polylineGeometry, pulseLineMaterial } from "../materials";
import { Callouts } from "../Overlay";
import { useHolo } from "../store";
import type { AgingTick, Callout, GenomeChrom, GenomeGene, GenomeTerm, Target, TargetAction } from "../types";

// Karyogram geometry. Mouse chromosomes are acrocentric: the centromere sits at one end, so every
// chromosome hangs from a common centromere line with base position 0 at the top.
const TOP = 1.95;
const SCALE = 4.0 / 195e6; // world units per base pair: chromosome 1 (195 Mb) is 4 units long
const R = 0.075;
const SPACING = 0.35;
const ARC = 0.085;
const BEAD_X = 0.17;
const TICK_X = -(R + 0.06);

const fmt = new Intl.NumberFormat("en-IN");
const coord = new Intl.NumberFormat("en-US");
const mb = (bp: number) => `${(bp / 1e6).toFixed(bp >= 1e7 ? 1 : 2)} Mb`;
const sci = (v: number) => (v >= 0.001 ? v.toFixed(3) : v.toExponential(1));

const COLLECTION: Record<GenomeTerm["collection"], { name: string; color: string }> = {
  go_bp: { name: "GO biological process", color: PALETTE.beam },
  reactome: { name: "Reactome pathway", color: PALETTE.amber },
  genage: { name: "GenAge ageing genes", color: PALETTE.rose },
  cellage: { name: "CellAge senescence genes", color: PALETTE.violet },
};

const chromX = (i: number, n: number) => (i - (n - 1) / 2) * SPACING;
const arcZ = (x: number) => 0.25 - ARC * x * x;
const yAt = (pos: number) => TOP - pos * SCALE;

// ------------------------------------------------------------------ information panel content

function chromTarget(c: GenomeChrom): Target {
  const peak = c.density.reduce((best, v, i) => (v > c.density[best] ? i : best), 0);
  return {
    id: `chr-${c.chrom}`,
    kind: "Chromosome",
    title: `Chromosome ${c.chrom}`,
    detail: `${mb(c.span)} annotated, ${fmt.format(c.genes)} genes in GENCODE M39`,
    rows: [
      ["Annotated span", mb(c.span)],
      ["Genes", fmt.format(c.genes)],
      ["Protein-coding genes", fmt.format(c.coding)],
      ["Densest 2 Mb", `${c.density[peak] ?? 0} protein-coding genes at ${mb(peak * c.binSize)}`],
      ["AGE-X stable genes here", String(c.agex)],
      ["Ageing-annotated genes here", String(c.aging)],
    ],
    body: "Brightness along the chromosome is protein-coding gene density per 2 Mb, a stand-in for the light bands of a stained karyotype. The centromere is at the top.",
  };
}

export function geneTarget(g: GenomeGene, kind = "AGE-X stable gene"): Target {
  const selected = g.folds !== undefined;
  return {
    id: g.id,
    kind,
    title: g.symbol,
    detail: selected
      ? `Chosen in ${g.folds} of ${g.nFolds} validation folds; chromosome ${g.chrom} at ${mb(g.start)}`
      : `Chromosome ${g.chrom} at ${mb(g.start)}, ${g.biotype.replaceAll("_", " ")}`,
    rows: [
      ["Location", `chr${g.chrom}:${coord.format(g.start)}-${coord.format(g.end)} (${g.strand})`],
      ["Biotype", g.biotype.replaceAll("_", " ")],
      ["Ensembl", g.geneId],
      ...(g.xref ? ([["MGI", g.xref]] as [string, string][]) : []),
      ...(selected ? ([["Selection", `${g.folds} of ${g.nFolds} folds, mean rank ${g.rank?.toFixed(1)}`]] as [string, string][]) : []),
      ["Human ortholog", g.orthologs.join(", ") || "none in MGI"],
      ["Ageing annotations", g.aging.join("; ") || "none"],
      ["Reactome", g.pathways.slice(0, 3).join("; ") || "none"],
      ["GO processes", g.processes.slice(0, 4).join("; ") || "none"],
    ],
    href: `/genome?gene=${encodeURIComponent(g.symbol)}#gene`,
    hrefLabel: "Open the gene record",
  };
}

function termTarget(t: GenomeTerm, enrichmentRun: string | null): Target {
  const significant = t.q < 0.05;
  return {
    id: `term-${t.collection}-${t.setId}`,
    kind: COLLECTION[t.collection].name,
    title: t.name,
    detail: `${t.overlap} of the stable genes are in this set of ${t.setSize} (${t.expected.toFixed(2)} expected by chance)`,
    rows: [
      ["ID", t.setId],
      ["Overlap", `${t.overlap} of ${t.setSize}`],
      ["Expected by chance", t.expected.toFixed(2)],
      ["Fold enrichment", t.fold ? `${t.fold.toFixed(1)}×` : "—"],
      ["p-value", sci(t.p)],
      ["FDR q-value", sci(t.q)],
      ["Genes", t.genes.join(", ")],
      ["Verdict", significant ? "Over-represented at FDR 0.05" : "Not significant once every tested set is accounted for"],
    ],
    body: "Over-representation says which annotations these genes share. It does not show that the pathway changes with age.",
    href: "/genome#enrichment",
    hrefLabel: "Show in the table",
    actions: enrichmentRun ? ([{ kind: "claim", id: `${enrichmentRun}|${t.collection}|${t.setId}`, label: "Record as a claim (E0)" }] satisfies TargetAction[]) : undefined,
  };
}

function agingTarget(tick: AgingTick): Target {
  const [chrom, start, symbol, flag] = tick;
  const sources = flag === 3 ? "GenAge and CellAge" : flag === 1 ? "GenAge" : "CellAge";
  return {
    id: `aging-${symbol}`,
    kind: "Ageing-annotated gene",
    title: symbol,
    detail: `In ${sources}; chromosome ${chrom} at ${mb(start)}`,
    rows: [
      ["Location", `chr${chrom}:${coord.format(start)}`],
      ["Listed in", sources],
    ],
    body: "Entries come from the HAGR databases, directly for mouse or through the human ortholog.",
    href: `/genome?gene=${encodeURIComponent(symbol)}#gene`,
    hrefLabel: "Open the gene record",
  };
}

// ------------------------------------------------------------------ labels

function Label({ position, text, tone, id, always = false }: { position: [number, number, number]; text: string; tone: string; id: string; always?: boolean }) {
  const labels = useHolo((s) => s.labels);
  const explore = useHolo((s) => s.explore);
  if (!labels || (!always && !explore)) return null;
  return (
    <group position={position}>
      <Html center zIndexRange={[4, 0]} style={{ pointerEvents: "none" }}>
        <button type="button" className={`holo-tag holo-tag-button tone-${tone}`} onClick={() => selectTarget(id)} title={text}>
          {text}
        </button>
      </Html>
    </group>
  );
}

// ------------------------------------------------------------------ scene

interface Placed {
  chrom: GenomeChrom;
  x: number;
  z: number;
  h: number;
}

const tmp = new THREE.Object3D();
const color = new THREE.Color();
const LO = new THREE.Color("#2c2a7a");
const MID = new THREE.Color(PALETTE.beam);
const HI = new THREE.Color(PALETTE.beamHot);

function Bands({ placed }: { placed: Placed[] }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const count = placed.reduce((n, p) => n + p.chrom.density.length, 0);
  const material = useMemo(() => holoMaterial({ intensity: 1.55, base: 0.42, fresnel: 1.5, irid: 0.45 }), []);
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const peak = Math.max(1, ...placed.filter((p) => p.chrom.chrom !== "Y").flatMap((p) => p.chrom.density));
    let k = 0;
    for (const { chrom, x, z } of placed) {
      chrom.density.forEach((d, i) => {
        const from = i * chrom.binSize;
        const to = Math.min(chrom.span, (i + 1) * chrom.binSize);
        const t = Math.sqrt(Math.min(1, d / peak));
        const height = Math.max(0.004, (to - from) * SCALE * 0.94);
        tmp.position.set(x, yAt((from + to) / 2), z);
        tmp.scale.set(R * (0.8 + 0.32 * t), height, R * (0.8 + 0.32 * t));
        tmp.updateMatrix();
        mesh.setMatrixAt(k, tmp.matrix);
        if (d === 0) color.copy(LO).multiplyScalar(0.18);
        else if (t < 0.55) color.copy(LO).lerp(MID, t / 0.55);
        else color.copy(MID).lerp(HI, (t - 0.55) / 0.45);
        mesh.setColorAt(k, color);
        k++;
      });
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [placed]);
  return (
    <instancedMesh ref={ref} args={[undefined, material, count]} frustumCulled={false}>
      <cylinderGeometry args={[1, 1, 1, 14, 1]} />
    </instancedMesh>
  );
}

function AgingTicks({ ticks, where, probe }: { ticks: AgingTick[]; where: Map<string, Placed>; probe: React.RefObject<THREE.Group | null> }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const setHover = useHolo((s) => s.setHover);
  const placed = useMemo(() => ticks.filter((t) => where.has(t[0])), [ticks, where]);
  const material = useMemo(() => holoMaterial({ intensity: 2.0, base: 0.7, fresnel: 1.2, irid: 0.2 }), []);
  useLayoutEffect(() => {
    const mesh = ref.current;
    if (!mesh) return;
    const rose = new THREE.Color(PALETTE.rose);
    const violet = new THREE.Color(PALETTE.violet);
    placed.forEach(([chrom, start, , flag], i) => {
      const p = where.get(chrom)!;
      tmp.position.set(p.x + TICK_X, yAt(start), p.z);
      tmp.scale.set(0.075, 0.013, 0.024);
      tmp.updateMatrix();
      mesh.setMatrixAt(i, tmp.matrix);
      mesh.setColorAt(i, flag & 1 ? rose : violet);
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingSphere();
  }, [placed, where]);

  const pick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation();
    if (e.instanceId === undefined || !probe.current) return;
    const tick = placed[e.instanceId];
    const p = where.get(tick[0])!;
    const marker = new THREE.Object3D();
    marker.position.set(p.x + TICK_X, yAt(tick[1]), p.z);
    probe.current.add(marker);
    document.body.style.cursor = "";
    setHover(null);
    selectStandIn(agingTarget(tick), marker, "aging");
  };

  if (!placed.length) return null;
  return (
    <instancedMesh
      ref={ref}
      args={[undefined, material, placed.length]}
      frustumCulled={false}
      onPointerMove={(e) => {
        e.stopPropagation();
        if (e.instanceId === undefined) return;
        const tick = placed[e.instanceId];
        document.body.style.cursor = "pointer";
        const target = agingTarget(tick);
        if (useHolo.getState().hover?.id !== target.id) {
          setHover({ id: target.id, title: target.title, detail: target.detail, position: [e.point.x, e.point.y, e.point.z] });
          sound.tick();
        }
      }}
      onPointerOut={() => {
        document.body.style.cursor = "";
        setHover(null);
      }}
      onClick={pick}
    >
      <boxGeometry args={[1, 1, 1]} />
    </instancedMesh>
  );
}

/** Quadratic arcs from each annotation node to the genes it contains, with light travelling toward the genes. */
function threadGeometry(from: THREE.Vector3, to: THREE.Vector3[], steps = 30) {
  const positions: number[] = [];
  const ts: number[] = [];
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  for (const end of to) {
    const control = from.clone().lerp(end, 0.5);
    control.z = Math.max(from.z, end.z) + 0.7;
    const curve = new THREE.QuadraticBezierCurve3(from, control, end);
    for (let i = 0; i < steps; i++) {
      curve.getPoint(i / steps, a);
      curve.getPoint((i + 1) / steps, b);
      positions.push(a.x, a.y, a.z, b.x, b.y, b.z);
      ts.push(i / steps, (i + 1) / steps);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("aT", new THREE.Float32BufferAttribute(ts, 1));
  return geometry;
}

/**
 * When a gene is selected, a short stretch of double helix unfurls beside it: a magnified,
 * schematic view of the DNA at that locus.
 */
function LocusZoom({ anchors }: { anchors: Map<string, THREE.Vector3> }) {
  const selected = useHolo((s) => s.selected?.id ?? null);
  const spin = useRef<THREE.Group>(null);
  const grow = useRef(0);
  const parts = useMemo(() => {
    const turns = 2.6;
    const height = 0.78;
    const radius = 0.075;
    const strand = (phase: number) =>
      new THREE.CatmullRomCurve3(
        Array.from({ length: 90 }, (_, i) => {
          const t = i / 89;
          const a = t * turns * Math.PI * 2 + phase;
          return new THREE.Vector3(Math.cos(a) * radius, (t - 0.5) * height, Math.sin(a) * radius);
        }),
      );
    const rungs: { pos: THREE.Vector3; quat: THREE.Quaternion; len: number }[] = [];
    for (let i = 0; i < 26; i++) {
      const t = (i + 0.5) / 26;
      const a = t * turns * Math.PI * 2;
      const p1 = new THREE.Vector3(Math.cos(a) * radius, (t - 0.5) * height, Math.sin(a) * radius);
      const p2 = new THREE.Vector3(Math.cos(a + Math.PI) * radius, (t - 0.5) * height, Math.sin(a + Math.PI) * radius);
      const dir = p2.clone().sub(p1);
      rungs.push({ pos: p1.clone().lerp(p2, 0.5), quat: new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize()), len: dir.length() });
    }
    return { a: strand(0), b: strand(Math.PI), rungs };
  }, []);
  const mats = useMemo(
    () => ({
      a: holoMaterial({ color: PALETTE.beam, intensity: 2.6, base: 0.6, irid: 0.5 }),
      b: holoMaterial({ color: PALETTE.violet, intensity: 2.6, base: 0.6, irid: 0.5 }),
      rung: holoMaterial({ color: PALETTE.amber, intensity: 2.2, base: 0.55, irid: 0.2 }),
      lens: holoMaterial({ color: PALETTE.beam, intensity: 0.8, base: 0.0, fresnel: 3.5, irid: 1, opacity: 0.45 }),
    }),
    [],
  );
  const anchor = selected ? anchors.get(selected) : undefined;
  useLayoutEffect(() => {
    grow.current = 0;
  }, [selected]);
  useFrame((_, dt) => {
    const g = spin.current;
    if (!g) return;
    grow.current = Math.min(1, grow.current + dt * 1.4);
    const e = 1 - Math.pow(1 - grow.current, 3);
    g.scale.set(e, Math.max(0.001, e), e);
    g.rotation.y += dt * 0.9 * Math.max(0.15, motion.scale);
  });
  if (!anchor) return null;
  return (
    <group position={[anchor.x + 0.4, anchor.y, anchor.z + 0.12]}>
      <mesh position={[-0.2, 0, -0.06]} rotation={[0, 0, Math.PI / 2]} material={mats.rung}>
        <cylinderGeometry args={[0.004, 0.004, 0.32, 5]} />
      </mesh>
      <mesh material={mats.lens}>
        <sphereGeometry args={[0.24, 28, 20]} />
      </mesh>
      <group ref={spin}>
        <mesh material={mats.a}>
          <tubeGeometry args={[parts.a, 160, 0.008, 6, false]} />
        </mesh>
        <mesh material={mats.b}>
          <tubeGeometry args={[parts.b, 160, 0.008, 6, false]} />
        </mesh>
        {parts.rungs.map((r, i) => (
          <mesh key={i} position={r.pos} quaternion={r.quat} material={mats.rung}>
            <cylinderGeometry args={[0.0045, 0.0045, r.len, 4]} />
          </mesh>
        ))}
      </group>
    </group>
  );
}

export function GenomeScene({ chromosomes, genes, terms, aging, found, enrichmentRun, callouts }: {
  chromosomes: GenomeChrom[];
  genes: GenomeGene[];
  terms: GenomeTerm[];
  aging: AgingTick[];
  found: GenomeGene | null;
  enrichmentRun: string | null;
  callouts: Callout[];
}) {
  const interact = useInteract();
  const root = useRef<THREE.Group>(null);
  const scanner = useRef<THREE.Group>(null);
  const probe = useRef<THREE.Group>(null);
  const beadRefs = useRef(new Map<string, THREE.Object3D>());
  const nodeRefs = useRef(new Map<string, THREE.Object3D>());

  const placed = useMemo<Placed[]>(
    () =>
      chromosomes.map((chrom, i) => {
        const x = chromX(i, chromosomes.length);
        return { chrom, x, z: arcZ(x), h: chrom.span * SCALE };
      }),
    [chromosomes],
  );
  const where = useMemo(() => new Map(placed.map((p) => [p.chrom.chrom, p])), [placed]);

  const beads = useMemo(
    () =>
      genes
        .filter((g) => where.has(g.chrom))
        .map((g) => {
          const p = where.get(g.chrom)!;
          return { gene: g, pos: new THREE.Vector3(p.x, yAt(g.start), p.z) };
        }),
    [genes, where],
  );
  const beadAt = useMemo(() => new Map(beads.map((b) => [b.gene.symbol, b.pos.clone().add(new THREE.Vector3(BEAD_X, 0, 0))])), [beads]);

  const nodes = useMemo(() => {
    const n = terms.length;
    return terms.map((term, i) => {
      const x = n > 1 ? -2.85 + (5.7 * i) / (n - 1) : 0;
      const pos = new THREE.Vector3(x, -1.72 + (i % 2 ? 0.34 : 0), 1.45 - 0.06 * x * x);
      const ends = term.genes.map((g) => beadAt.get(g)).filter((v): v is THREE.Vector3 => Boolean(v));
      const size = 0.075 + 0.022 * Math.min(5, -Math.log10(Math.max(term.p, 1e-12)));
      return { term, pos, size, geometry: threadGeometry(pos, ends), material: pulseLineMaterial(COLLECTION[term.collection].color, 0.32, 0.35) };
    });
  }, [terms, beadAt]);

  const mats = useMemo(
    () => ({
      shell: holoMaterial({ color: PALETTE.beam, intensity: 0.9, base: 0.03, fresnel: 2.6, irid: 0.9, opacity: 0.75 }),
      centromere: holoMaterial({ color: PALETTE.beamHot, intensity: 2.6, base: 0.55, irid: 0.3 }),
      telomere: holoMaterial({ color: PALETTE.violet, intensity: 2.2, base: 0.5, irid: 0.2 }),
      ring: holoMaterial({ color: PALETTE.amber, intensity: 2.8, base: 0.65, irid: 0.25, fresnel: 1.4 }),
      bead: holoMaterial({ color: PALETTE.amber, intensity: 3.2, base: 0.85, irid: 0.15, fresnel: 1.2 }),
      stem: holoMaterial({ color: PALETTE.amber, intensity: 1.8, base: 0.5, irid: 0 }),
      found: holoMaterial({ color: PALETTE.beamHot, intensity: 3.6, base: 0.9, irid: 0.4 }),
      beam: holoMaterial({ color: PALETTE.beam, intensity: 2.2, base: 0.25, fresnel: 1.2, irid: 0.2, opacity: 0.6 }),
      valid: holoMaterial({ color: PALETTE.gold, intensity: 2.6, base: 0.5, irid: 1 }),
      node: Object.fromEntries(
        (Object.keys(COLLECTION) as GenomeTerm["collection"][]).map((k) => [
          k,
          {
            ghost: holoMaterial({ color: COLLECTION[k].color, wireframe: true, intensity: 1.4, base: 0.6, irid: 0.2, opacity: 0.75 }),
            core: holoMaterial({ color: COLLECTION[k].color, intensity: 2.6, base: 0.6, irid: 0.3 }),
          },
        ]),
      ) as Record<GenomeTerm["collection"], { ghost: THREE.ShaderMaterial; core: THREE.ShaderMaterial }>,
    }),
    [],
  );
  const scanGeo = useMemo(() => {
    const pts: THREE.Vector3[] = [];
    const half = ((chromosomes.length - 1) / 2) * SPACING + 0.3;
    for (let i = 0; i <= 120; i++) {
      const x = -half + (2 * half * i) / 120;
      pts.push(new THREE.Vector3(x, 0, arcZ(x) + 0.12));
    }
    return polylineGeometry(pts);
  }, [chromosomes.length]);
  const scanMat = useMemo(() => pulseLineMaterial(PALETTE.beamHot, 0.6, 0.55), []);

  useFrame((_, dt) => {
    // Read the pointer state here rather than subscribing, so hovering doesn't re-render the scene.
    const state = useHolo.getState();
    const highlight = state.highlight;
    const hover = state.hover?.id ?? null;
    const selected = state.selected?.id ?? null;
    const t = holoTime();
    if (root.current) root.current.rotation.y = Math.sin(t * 0.09) * 0.1 * Math.min(1, motion.scale);
    if (scanner.current) {
      const longest = Math.max(...placed.map((p) => p.h), 1);
      scanner.current.position.y = TOP - ((t * 0.12) % 1) * (longest + 0.2);
    }
    // The annotation in focus lights its threads and the genes it contains.
    const active = [selected, hover, highlight].find((id) => id?.startsWith("term-")) ?? null;
    const activeGenes = new Set(active ? nodes.find((n) => `term-${n.term.collection}-${n.term.setId}` === active)?.term.genes ?? [] : []);
    for (const n of nodes) {
      const id = `term-${n.term.collection}-${n.term.setId}`;
      const goal = active ? (id === active ? 1.2 : 0.07) : 0.42;
      const u = n.material.uniforms.uOpacity;
      u.value = THREE.MathUtils.damp(u.value, goal, 6, dt);
      const obj = nodeRefs.current.get(id);
      if (obj) {
        const s = THREE.MathUtils.damp(obj.scale.x, id === active ? 1.5 : 1, 8, dt);
        obj.scale.setScalar(s);
        obj.rotation.y += dt * 0.5 * motion.scale;
        obj.rotation.x += dt * 0.2 * motion.scale;
      }
    }
    beadRefs.current.forEach((obj, id) => {
      const symbol = id.slice(5);
      const lit = id === selected || id === hover || id === highlight || activeGenes.has(symbol);
      const breathe = 1 + Math.sin(t * 2.2 + symbol.length) * 0.06;
      obj.scale.setScalar(THREE.MathUtils.damp(obj.scale.x, (lit ? 1.7 : 1) * breathe, 9, dt));
    });
  });

  const showFound = found && where.has(found.chrom) && !genes.some((g) => g.id === found.id) ? found : null;
  const foundPos = useMemo(() => {
    if (!showFound) return null;
    const p = where.get(showFound.chrom)!;
    return new THREE.Vector3(p.x, yAt(showFound.start), p.z);
  }, [showFound, where]);
  const anchors = useMemo(() => {
    const out = new Map(beads.map((b) => [b.gene.id, b.pos.clone().add(new THREE.Vector3(BEAD_X, 0, 0))]));
    if (showFound && foundPos) out.set(showFound.id, foundPos.clone().add(new THREE.Vector3(R * 2.1, 0, 0)));
    return out;
  }, [beads, showFound, foundPos]);

  return (
    <group>
      <group ref={root}>
        <group ref={probe} />
        <Bands placed={placed} />
        {placed.map(({ chrom, x, z, h }) => (
          <group key={chrom.chrom}>
            <mesh position={[x, TOP - h / 2, z]} material={mats.shell} {...interact(chromTarget(chrom))}>
              <capsuleGeometry args={[R * 1.32, h, 6, 16]} />
            </mesh>
            <mesh position={[x, TOP + 0.02, z]} material={mats.centromere}>
              <sphereGeometry args={[R * 0.95, 18, 12]} />
            </mesh>
            <mesh position={[x, TOP - h - 0.01, z]} material={mats.telomere}>
              <sphereGeometry args={[R * 0.7, 14, 10]} />
            </mesh>
            <Label position={[x, TOP + 0.26, z]} text={chrom.chrom} tone={chrom.agex ? "warn" : "live"} id={`chr-${chrom.chrom}`} always />
          </group>
        ))}
        <AgingTicks ticks={aging} where={where} probe={probe} />

        {beads.map(({ gene, pos }) => {
          const handlers = interact(geneTarget(gene));
          return (
            <group
              key={gene.id}
              position={pos}
              {...handlers}
              ref={(o: THREE.Group | null) => {
                handlers.ref(o);
                if (o) beadRefs.current.set(gene.id, o);
                else beadRefs.current.delete(gene.id);
              }}
            >
              <mesh rotation={[Math.PI / 2, 0, 0]} material={mats.ring}>
                <torusGeometry args={[R * 1.55, 0.011, 8, 36]} />
              </mesh>
              <mesh position={[BEAD_X / 2 + 0.02, 0, 0]} rotation={[0, 0, Math.PI / 2]} material={mats.stem}>
                <cylinderGeometry args={[0.006, 0.006, BEAD_X - 0.08, 5]} />
              </mesh>
              <mesh position={[BEAD_X, 0, 0]} material={mats.bead}>
                <sphereGeometry args={[0.042, 18, 12]} />
              </mesh>
            </group>
          );
        })}
        {beads.map(({ gene, pos }) => (
          <Label key={`l-${gene.id}`} position={[pos.x + BEAD_X + 0.05, pos.y, pos.z]} text={gene.symbol} tone="warn" id={gene.id} />
        ))}

        {showFound && foundPos ? (
          <>
            <group position={foundPos} {...interact(geneTarget(showFound, "Gene you looked up"))}>
              <mesh rotation={[Math.PI / 2, 0, 0]} material={mats.found}>
                <torusGeometry args={[R * 2.1, 0.016, 8, 40]} />
              </mesh>
              <mesh material={mats.beam}>
                <cylinderGeometry args={[0.012, 0.012, 1.1, 6, 1, true]} />
              </mesh>
            </group>
            <Label position={[foundPos.x - 0.3, foundPos.y + 0.12, foundPos.z]} text={showFound.symbol} tone="valid" id={showFound.id} always />
          </>
        ) : null}

        {nodes.map(({ term, pos, size, geometry, material }) => {
          const id = `term-${term.collection}-${term.setId}`;
          const handlers = interact(termTarget(term, enrichmentRun));
          const significant = term.q < 0.05;
          const m = mats.node[term.collection];
          return (
            <group key={id}>
              <lineSegments geometry={geometry} material={material} />
              <group
                position={pos}
                {...handlers}
                ref={(o: THREE.Group | null) => {
                  handlers.ref(o);
                  if (o) nodeRefs.current.set(id, o);
                  else nodeRefs.current.delete(id);
                }}
              >
                <mesh material={significant ? mats.valid : m.ghost}>
                  {term.collection === "reactome" ? <octahedronGeometry args={[size, 0]} /> : term.collection === "go_bp" ? <icosahedronGeometry args={[size, 1]} /> : <dodecahedronGeometry args={[size, 0]} />}
                </mesh>
                <mesh material={m.core}>
                  <sphereGeometry args={[size * 0.32, 14, 10]} />
                </mesh>
              </group>
              <Label position={[pos.x, pos.y - size - 0.12, pos.z]} text={term.name.length > 30 ? `${term.name.slice(0, 29)}…` : term.name} tone={significant ? "valid" : "ghost"} id={id} />
            </group>
          );
        })}

        <LocusZoom anchors={anchors} />

        <group ref={scanner}>
          <lineSegments geometry={scanGeo} material={scanMat} />
        </group>
      </group>
      <Callouts items={callouts} />
    </group>
  );
}
