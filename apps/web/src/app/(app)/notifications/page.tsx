import type { Metadata } from "next";
import { AlertsPanel } from "@/components/alerts/AlertsPanel";

export const metadata: Metadata = { title: "Notifications" };

export default function Page() {
  return <AlertsPanel />;
}
