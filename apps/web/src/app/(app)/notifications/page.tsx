import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Notifications" };

export default function Page() {
  return (
    <PhasePage
      href="/notifications"
      planned={[
    "In-app, email and WhatsApp delivery",
    "Per-user notification preferences",
      ]}
    />
  );
}
