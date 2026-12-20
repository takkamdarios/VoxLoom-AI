import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Quality" };

export default function Page() {
  return (
    <PhasePage
      href="/quality"
      planned={[
    "Judge scoring and brand-safety checks",
    "Vocabulary rule enforcement on drafts",
      ]}
    />
  );
}
