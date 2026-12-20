import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Strategy" };

export default function Page() {
  return (
    <PhasePage
      href="/strategy"
      planned={[
    "Content pillars and goal setting",
    "Campaign plans drafted by strategy agents for your approval",
      ]}
    />
  );
}
