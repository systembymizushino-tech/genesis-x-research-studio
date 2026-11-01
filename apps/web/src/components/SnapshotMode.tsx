"use client";

import { useEffect } from "react";

import { useHolo } from "./holo/store";

/** Marks a hosted, read-only copy: hides every action and says when the data was captured. */
export function SnapshotMode({ capturedAt }: { capturedAt: string }) {
  useEffect(() => {
    useHolo.setState({ readOnly: true });
  }, []);
  const date = new Date(capturedAt).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" });
  return (
    <p className="snapshot-note" title="This copy of the dashboard shows data recorded from the GENESIS-X API. It does not update, and actions are switched off.">
      Read-only snapshot of {date}
    </p>
  );
}
