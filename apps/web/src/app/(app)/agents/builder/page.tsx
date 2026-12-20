import type { Metadata } from "next";
import { PhasePage } from "@/components/ui/PhasePage";

export const metadata: Metadata = { title: "Agent Builder" };

export default function Page() {
  return (
    <PhasePage
      href="/agents/builder"
      planned={[
    "Compose agents from tools, prompts and model profiles",
    "Versioned agent definitions with review requirements",
    "Sandboxed dry-runs before activation",
      ]}
    />
  );
}
