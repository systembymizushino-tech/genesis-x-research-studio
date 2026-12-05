// Pages for the scientific domains, grouped along the discovery chain (blueprint section 21).
// Shared by the top bar's Domains menu and the overview; add a page here when its domain ships.

export interface DomainPage {
  domain: string;
  label: string;
  href: string;
  blurb: string;
}

export interface DomainGroup {
  title: string;
  pages: DomainPage[];
}

export const DOMAIN_GROUPS: DomainGroup[] = [
  {
    title: "Decisions",
    pages: [
      { domain: "X", label: "Portfolio", href: "/portfolio", blurb: "Where the next unit of effort should go, lane by lane" },
      { domain: "Y", label: "Frontier", href: "/frontier", blurb: "Frontier directions with kill criteria, and conformal sets for AGE-X donors" },
    ],
  },
  {
    title: "Biology and data",
    pages: [
      { domain: "B", label: "Biology tour", href: "/biology", blurb: "From gene to protein, with AGE-X's numbers" },
      { domain: "C", label: "Genome", href: "/genome", blurb: "Chromosomes, AGE-X genes, enrichment" },
      { domain: "B", label: "Ageing atlas", href: "/ageing", blurb: "Hallmarks across tissues, senescence and the epigenetic clock" },
      { domain: "C", label: "Ageing genes", href: "/expression", blurb: "Differential expression, interaction networks, human genetics" },
    ],
  },
  {
    title: "Experiments and computation",
    pages: [
      { domain: "H", label: "Experiment value", href: "/experiments", blurb: "Which experiment teaches the most per unit cost" },
      { domain: "I", label: "Quantum bench", href: "/quantum", blurb: "Simulated VQE against classical chemistry" },
      { domain: "V", label: "Lab controller", href: "/lab", blurb: "Plates checked by interlocks, a simulated robot, release by approval" },
    ],
  },
  {
    title: "Mechanism and evidence",
    pages: [
      { domain: "D", label: "Falsification", href: "/causal", blurb: "Pre-registered tests that try to break AGE-X" },
      { domain: "K", label: "Knowledge graph", href: "/knowledge", blurb: "Hetionet, ontologies and the discovery lineage" },
      { domain: "W", label: "Readiness", href: "/readiness", blurb: "How far each candidate is from development, and what blocks it" },
    ],
  },
];

export const DOMAIN_HREFS = DOMAIN_GROUPS.flatMap((g) => g.pages.map((p) => p.href));
