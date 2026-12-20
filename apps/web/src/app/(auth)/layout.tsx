"use client";

import Link from "next/link";
import { LanguageSwitcher } from "@/components/i18n/LanguageSwitcher";
import { ThemeSwitcher } from "@/components/theme/ThemeSwitcher";
import { SignalBeaconLogo } from "@/components/brand/SignalBeaconLogo";
import { useT } from "@/lib/i18n/locale-context";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  const t = useT();
  return (
    <div className="vl-ambient flex min-h-screen flex-col items-center justify-center px-4 py-10">
      <div className="mb-6 flex flex-wrap items-center justify-center gap-2">
        <ThemeSwitcher compact />
        <LanguageSwitcher compact />
      </div>
      <Link href="/login" className="mb-8" aria-label="VoxLoom AI">
        <SignalBeaconLogo size={84} showWordmark layout="stacked" />
      </Link>
      <div className="w-full max-w-md">{children}</div>
      <p className="mt-8 max-w-md text-center text-xs text-muted/70">{t("auth.disclaimer")}</p>
    </div>
  );
}
