"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const NAV = [
  { href: "/", label: "Research home" },
  { href: "/modules", label: "Module registry" },
  { href: "/workflows", label: "Workflows" },
  { href: "/evidence", label: "Evidence center" },
  { href: "/models", label: "Models & AGE-X" },
  { href: "/governance", label: "Governance" },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark" aria-hidden>
          GX
        </div>
        <div>
          <div className="brand-title">GENESIS-X</div>
          <div className="brand-sub">RESEARCH STUDIO</div>
        </div>
      </div>
      <nav aria-label="Main">
        <ul className="nav-list">
          {NAV.map((item) => {
            const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
            return (
              <li key={item.href}>
                <Link className={`nav-item${active ? " active" : ""}`} href={item.href} aria-current={active ? "page" : undefined}>
                  {item.label}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <p className="sidebar-note">
        Predictions are labelled with model version, validation status and limitations. Planned modules answer 501 until they ship.
      </p>
    </aside>
  );
}
