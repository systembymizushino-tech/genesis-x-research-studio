"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { QualitySwitch } from "./holo/QualitySwitch";
import { SoundToggle } from "./holo/SoundToggle";

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/modules", label: "Modules" },
  { href: "/workflows", label: "Workflows" },
  { href: "/evidence", label: "Evidence" },
  { href: "/models", label: "Models" },
  { href: "/datasets", label: "Datasets" },
  { href: "/biology", label: "Biology" },
  { href: "/genome", label: "Genome" },
  { href: "/governance", label: "Governance" },
];

function Mark() {
  // Two strands crossing: the helix that anchors every projection.
  return (
    <svg className="mark" viewBox="0 0 32 32" aria-hidden>
      <path d="M9 3c0 7 14 7 14 13S9 22 9 29" />
      <path d="M23 3c0 7-14 7-14 13s14 6 14 13" />
      <path d="M11 8h10M12 16h8M11 24h10" />
    </svg>
  );
}

export function TopRail() {
  const pathname = usePathname();
  const nav = useRef<HTMLElement>(null);
  useEffect(() => {
    // Keep the current page's tab visible when the tab strip scrolls on narrow screens.
    nav.current?.querySelector<HTMLElement>("a.on")?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }, [pathname]);
  return (
    <header className="rail">
      <Link href="/" className="brand" aria-label="GENESIS-X Research Studio, overview">
        <Mark />
        <span className="brand-name">GENESIS-X</span>
        <span className="brand-sub">Research Studio</span>
      </Link>
      <nav ref={nav} aria-label="Main" className="rail-nav">
        {NAV.map((item) => {
          const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          return (
            <Link key={item.href} href={item.href} className={active ? "on" : undefined} aria-current={active ? "page" : undefined}>
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="rail-tools">
        <SoundToggle />
        <QualitySwitch />
      </div>
    </header>
  );
}
