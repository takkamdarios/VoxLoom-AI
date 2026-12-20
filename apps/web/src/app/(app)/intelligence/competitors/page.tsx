import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Competitors" };

export default function Page() {
  return (
    <PhasePage
      href="/intelligence/competitors"
      planned={[
    "Public-profile tracking for competitors you add",
    "Benchmarking against your own verified metrics",
      ]}
    />
  );
}
