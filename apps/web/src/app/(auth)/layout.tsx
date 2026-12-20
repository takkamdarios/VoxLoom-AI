import Link from "next/link";
import { SignalBeaconLogo } from "@/components/brand/SignalBeaconLogo";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="vl-ambient flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <Link href="/login" className="mb-8" aria-label="VoxLoom AI">
        <SignalBeaconLogo size={84} showWordmark layout="stacked" />
      </Link>
      <div className="w-full max-w-md">{children}</div>
      <p className="mt-8 max-w-md text-center text-xs text-muted/70">
        Connectors and publishing stay disconnected until verified. No fake accounts, no simulated live metrics.
      </p>
    </div>
  );
}
