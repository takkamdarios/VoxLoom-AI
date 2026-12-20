"use client";

import { useEffect, useState } from "react";
import { SignalBeaconLogo } from "@/components/brand/SignalBeaconLogo";

export interface ConnectingBeaconProps {
  /** True while a connect / test request is in flight. */
  busy: boolean;
  /** Brand tagline shown under the logo. */
  tagline: string;
  /** What is happening right now, e.g. "Testing TikTok…". */
  label: string;
  /** Avoid flashing the overlay for near-instant requests. */
  delayMs?: number;
}

/**
 * Full-screen Signal Beacon overlay shown while a connection request is busy. It is a progress affordance
 * only — it never implies the connection succeeded.
 */
export function ConnectingBeacon({ busy, tagline, label, delayMs = 250 }: ConnectingBeaconProps) {
  const [elapsed, setElapsed] = useState(false);

  useEffect(() => {
    if (!busy) {
      setElapsed(false);
      return;
    }
    if (delayMs <= 0) {
      setElapsed(true);
      return;
    }
    const id = window.setTimeout(() => setElapsed(true), delayMs);
    return () => window.clearTimeout(id);
  }, [busy, delayMs]);

  if (!busy || !elapsed) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      aria-busy="true"
      data-testid="connecting-beacon"
      className="fixed inset-0 z-[60] flex flex-col items-center justify-center gap-5 bg-bg/85 px-6 text-center backdrop-blur-md"
    >
      <SignalBeaconLogo size={88} animated />
      <p className="max-w-sm text-lg font-semibold tracking-tight text-fg">{tagline}</p>
      <p className="text-sm text-muted">{label}</p>
    </div>
  );
}
