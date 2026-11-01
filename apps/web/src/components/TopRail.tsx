"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { DOMAIN_GROUPS, DOMAIN_HREFS } from "@/lib/domains";

import { QualitySwitch } from "./holo/QualitySwitch";
import { SoundToggle } from "./holo/SoundToggle";

const NAV = [
  { href: "/", label: "Overview" },
  { href: "/modules", label: "Modules" },
  { href: "/workflows", label: "Workflows" },
  { href: "/evidence", label: "Evidence" },
  { href: "/models", label: "Models" },
  { href: "/datasets", label: "Datasets" },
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
      <DomainsMenu pathname={pathname} />
      <div className="rail-tools">
        <SoundToggle />
        <QualitySwitch />
      </div>
    </header>
  );
}

/** Every domain page, grouped along the discovery chain, in one panel under the bar. */
function DomainsMenu({ pathname }: { pathname: string }) {
  const [open, setOpen] = useState(false);
  const panel = useRef<HTMLDivElement>(null);
  const active = DOMAIN_HREFS.some((href) => pathname.startsWith(href));
  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    const onClick = (e: MouseEvent) => {
      if (!(e.target as HTMLElement).closest(".domains")) setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener("click", onClick);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("click", onClick);
    };
  }, [open]);
  return (
    <div className="domains">
      <button type="button" className={`domains-toggle${active ? " on" : ""}`} aria-expanded={open} aria-controls="domains-panel" onClick={() => setOpen(!open)}>
        Domains
      </button>
      {open ? (
        <div id="domains-panel" ref={panel} className="domains-panel">
          {DOMAIN_GROUPS.map((group) => (
            <section key={group.title}>
              <h2>{group.title}</h2>
              <ul>
                {group.pages.map((page) => (
                  <li key={page.href}>
                    <Link href={page.href} className={pathname.startsWith(page.href) ? "on" : undefined}>
                      <span className="domains-id">{page.domain}</span>
                      <span>
                        <strong>{page.label}</strong>
                        <small>{page.blurb}</small>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </div>
      ) : null}
    </div>
  );
}
