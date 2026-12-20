import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Audit" };

export default function Page() {
  return (
    <PhasePage
      href="/audit"
      planned={[
    "Append-only trail of agent and human actions",
    "Filter by actor, agent and workspace",
      ]}
    />
  );
}
