import "@fontsource-variable/unbounded";
import "@fontsource-variable/geologica";
import "@fontsource/ibm-plex-mono/400.css";
import "./globals.css";

import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { HoloStage } from "@/components/holo/HoloStage";
import { ExploreOverlay } from "@/components/holo/ExploreOverlay";
import { Hud } from "@/components/holo/Hud";
import { SnapshotMode } from "@/components/SnapshotMode";
import { TopRail } from "@/components/TopRail";
import { snapshotInfo } from "@/lib/api";

export const metadata: Metadata = {
  title: "GENESIS-X Research Studio",
  description: "Evidence-first research platform for AGE-X, OMNI-GENOME-X and connected modules.",
};

export const viewport: Viewport = { themeColor: "#01040c", colorScheme: "dark" };

export default function RootLayout({ children }: { children: ReactNode }) {
  const snapshot = snapshotInfo();
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#content">Skip to content</a>
        <HoloStage />
        <TopRail />
        {snapshot ? <SnapshotMode capturedAt={snapshot.capturedAt} /> : null}
        <main id="content" className="main">{children}</main>
        <Hud />
        <ExploreOverlay />
      </body>
    </html>
  );
}
