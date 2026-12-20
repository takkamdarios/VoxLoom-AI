import type { Metadata } from "next";
import { CapabilityGate } from "@/components/ui/CapabilityGate";

export const metadata: Metadata = { title: "Analytics" };

export default function Page() {
  return <CapabilityGate id="analytics" />;
}
