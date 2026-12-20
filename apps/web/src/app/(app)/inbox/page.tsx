import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Inbox" };

export default function Page() {
  return (
    <PhasePage
      href="/inbox"
      planned={[
    "Comment and message triage once a platform is connected",
    "Suggested replies that always require approval",
      ]}
    />
  );
}
