import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Calendar" };

export default function Page() {
  return (
    <PhasePage
      href="/calendar"
      planned={[
    "Scheduling with timezone and DST handling",
    "Pause / cancel for queued posts",
      ]}
    />
  );
}
