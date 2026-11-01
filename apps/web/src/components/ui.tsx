import type { ReactNode } from "react";

import { DecodeText } from "./holo/DecodeText";
import { ExploreButton } from "./holo/ExploreOverlay";

export { when } from "@/lib/format";

const STATUS_LABEL: Record<string, string> = {
  existing_verified: "Verified",
  existing_unverified: "Unverified",
  partially_implemented: "Partially implemented",
  planned: "Planned",
  experimental: "Experimental",
  validated_for_scope: "Validated for scope",
  retired: "Retired",
  succeeded: "Succeeded",
  running: "Running",
  queued: "Queued",
  failed: "Failed",
  cancelled: "Cancelled",
  requires_approval: "Needs approval",
  evaluated: "Evaluated",
  reviewed: "Reviewed",
  reproduced: "Reproduced",
  approved_for_use: "Approved for use",
  registered: "Registered",
  monitored: "Monitored",
  superseded: "Superseded",
  pending: "Pending",
  proposed: "Proposed",
  under_review: "Under review",
  supported: "Supported",
  contradicted: "Contradicted",
  replicated: "Replicated",
  passed: "Passed",
  passed_with_warnings: "Passed with warnings",
  not_run: "Not run",
};

// Same encoding as the projection: working = solid light, planned = dashed outline.
const TONE: Record<string, string> = {
  existing_verified: "valid",
  validated_for_scope: "valid",
  approved_for_use: "valid",
  replicated: "valid",
  partially_implemented: "live",
  existing_unverified: "live",
  succeeded: "live",
  running: "live",
  evaluated: "live",
  reviewed: "live",
  reproduced: "live",
  monitored: "live",
  supported: "live",
  passed: "live",
  experimental: "warn",
  requires_approval: "warn",
  pending: "warn",
  under_review: "warn",
  passed_with_warnings: "warn",
  failed: "fault",
  contradicted: "fault",
  retired: "quiet",
  superseded: "quiet",
  cancelled: "quiet",
};

export function Status({ value }: { value: string }) {
  return <span className={`pill tone-${TONE[value] ?? "ghost"}`}>{STATUS_LABEL[value] ?? value.replaceAll("_", " ")}</span>;
}

export interface Reading {
  value: string;
  label: string;
}

/** Page title over the projection. Readings are also drawn as callouts on the specimen on wide screens. */
export function Hero({ title, lede, readings, children, showReadings = false }: { title: string; lede: ReactNode; readings?: Reading[]; children?: ReactNode; showReadings?: boolean }) {
  return (
    <section className="hero">
      <div className="hero-copy">
        <h1><DecodeText text={title} /></h1>
        <p className="lede">{lede}</p>
        <div className="hero-explore">
          <ExploreButton className="btn btn-explore" />
          <span className="muted">or click anything in the hologram</span>
        </div>
        {readings?.length ? (
          <dl className={`readings${showReadings ? " always" : ""}`}>
            {readings.map((r) => (
              <div key={r.label}>
                <dt>{r.label}</dt>
                <dd>{r.value}</dd>
              </div>
            ))}
          </dl>
        ) : null}
        {children ? <div className="hero-actions">{children}</div> : null}
      </div>
    </section>
  );
}

export function Panel({ title, caption, children, action, id }: { title: string; caption?: ReactNode; children: ReactNode; action?: ReactNode; id?: string }) {
  return (
    <section className="panel" id={id}>
      <div className="panel-head">
        <div>
          <h2>{title}</h2>
          {caption ? <p className="caption">{caption}</p> : null}
        </div>
        {action}
      </div>
      <div className="panel-body">{children}</div>
    </section>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function ApiError({ message, code }: { message: string; code: string }) {
  return (
    <div className="api-error" role="alert">
      <strong>{code === "api_unreachable" ? "The API isn't answering" : `Request failed (${code})`}</strong>
      <span>{message}</span>
    </div>
  );
}

export function Legend() {
  return (
    <p className="legend">
      <span><i className="key key-solid" /> Solid light: built and working</span>
      <span><i className="key key-valid" /> White core: validated for its scope</span>
      <span><i className="key key-warn" /> Amber: experimental or waiting on a person</span>
      <span><i className="key key-ghost" /> Wireframe: planned, not built yet</span>
    </p>
  );
}
