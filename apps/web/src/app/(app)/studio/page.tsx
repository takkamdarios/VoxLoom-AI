import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Studio" };

export default function Page() {
  return (
    <PhasePage
      href="/studio"
      planned={[
    "Media library and FFmpeg render pipeline",
    "Provider adapters with budget gates",
      ]}
    />
  );
}
