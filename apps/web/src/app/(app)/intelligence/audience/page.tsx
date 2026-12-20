import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Audience" };

export default function Page() {
  return (
    <PhasePage
      href="/intelligence/audience"
      planned={[
    "Audience segments built from connected-account analytics",
    "Sentiment and engagement behaviour",
      ]}
    />
  );
}
