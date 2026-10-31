// Server-side helpers for building the projection payload of a page.
import type { Callout, CoreNode, SceneSpec } from "@/components/holo/types";

import type { Registry } from "./api";

export function noSignal(): SceneSpec {
  return {
    scene: "nosignal",
    callouts: [{ id: "offline", value: "No signal", label: "the API is not reachable", anchor: [-1.9, 0.5, 0], side: "left", tone: "fault" }],
  };
}

/** Stack callouts down the left flank of the specimen. */
export function leftColumn(items: Omit<Callout, "anchor" | "side">[], x = -2.4, top = 2.0, step = 1.25): Callout[] {
  return items.map((c, i) => ({ ...c, side: "left", anchor: [x + Math.abs(i - (items.length - 1) / 2) * 0.18, top - i * step, 0.4] }));
}

export const START_API = "genesis-x serve";

export function registryNodes(registry: Registry): CoreNode[] {
  return [
    ...registry.services.map((s) => ({ id: s.id, name: s.name, kind: "service" as const, status: s.status, href: `/modules#${s.id}` })),
    ...registry.domains.map((d) => ({ id: d.id, name: d.name, kind: "domain" as const, status: d.status, href: `/modules#${d.id}` })),
  ];
}
