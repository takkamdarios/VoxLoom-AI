import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Trends" };

export default function Page() {
  return (
    <PhasePage
      href="/intelligence/trends"
      planned={[
    "Platform trend ingestion once a connector is authorised",
    "Topic momentum and sound/format detection",
      ]}
    />
  );
}
