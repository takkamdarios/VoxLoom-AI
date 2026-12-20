import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Approvals" };

export default function Page() {
  return (
    <PhasePage
      href="/approvals"
      planned={[
    "Review queue for every agent-produced draft",
    "Approve, request changes, or reject with audit trail",
      ]}
    />
  );
}
