import type { Metadata } from "next";
import { Suspense } from "react";
import { PermissionsPanel } from "@/components/permissions/PermissionsPanel";

export const metadata: Metadata = { title: "Permissions" };

export default function Page() {
  return (
    <Suspense fallback={null}>
      <PermissionsPanel />
    </Suspense>
  );
}
