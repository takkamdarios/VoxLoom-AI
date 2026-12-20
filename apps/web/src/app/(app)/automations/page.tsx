import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Automations" };

export default function Page() {
  return (
    <PhasePage
      href="/automations"
      planned={[
    "Idempotent workflows and triggers",
    "Delivery rules and failure handling",
      ]}
    />
  );
}
