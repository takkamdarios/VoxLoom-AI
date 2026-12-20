import type { Metadata } from "next";
import { CapabilityGate } from "@/components/ui/CapabilityGate";

export const metadata: Metadata = { title: "Strategy" };

export default function Page() {
  return <CapabilityGate id="strategy" />;
}
