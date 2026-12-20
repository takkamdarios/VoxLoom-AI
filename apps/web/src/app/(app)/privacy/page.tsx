import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Privacy" };

export default function Page() {
  return (
    <PhasePage
      href="/privacy"
      planned={[
    "Retention and deletion controls",
    "Consent records and data export",
      ]}
    />
  );
}
