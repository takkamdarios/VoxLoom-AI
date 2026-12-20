"use client";

import { Suspense } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { useT } from "@/lib/i18n/locale-context";
import { OverviewDashboard } from "./OverviewDashboard";

export default function OverviewPage() {
  const t = useT();
  return (
    <Suspense fallback={<BeaconLoader fullscreen label={t("overview.loading")} />}>
      <OverviewDashboard />
    </Suspense>
  );
}
