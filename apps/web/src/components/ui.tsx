import type { ReactNode } from "react";

const STATUS_LABEL: Record<string, string> = {
  existing_verified: "Verified",
  existing_unverified: "Unverified",
  partially_implemented: "Partial",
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
  approved_for_use: "Approved",
  registered: "Registered",
  pending: "Pending",
};

const TONE: Record<string, string> = {
  partially_implemented: "info",
  existing_verified: "good",
  validated_for_scope: "good",
  succeeded: "good",
  approved_for_use: "good",
  planned: "quiet",
  retired: "quiet",
  queued: "quiet",
  cancelled: "quiet",
  experimental: "warn",
  requires_approval: "warn",
  pending: "warn",
  evaluated: "info",
  reviewed: "info",
  running: "info",
  failed: "bad",
};

export function Status({ value }: { value: string }) {
  return <span className={`pill pill-${TONE[value] ?? "quiet"}`}>{STATUS_LABEL[value] ?? value}</span>;
}

export function PageHeader({ eyebrow, title, children }: { eyebrow: string; title: string; children?: ReactNode }) {
  return (
    <header className="page-header">
      <div className="eyebrow">{eyebrow}</div>
      <h1>{title}</h1>
      {children ? <p className="subtitle">{children}</p> : null}
    </header>
  );
}

export function Panel({ title, caption, children, action }: { title: string; caption?: string; children: ReactNode; action?: ReactNode }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2 className="panel-title">{title}</h2>
          {caption ? <p className="panel-caption">{caption}</p> : null}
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
      <strong>{code === "api_unreachable" ? "API offline" : "Request failed"}</strong>
      <span>{message}</span>
    </div>
  );
}

export function when(value: string | null | undefined) {
  if (!value) return "—";
  return new Date(value).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}
