import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Analytics" };

export default function Page() {
  return (
    <PhasePage
      href="/analytics"
      planned={[
    "Cross-platform reporting from verified connector data",
    "Exports with data provenance",
      ]}
    />
  );
}
