"use client";

import clsx from "clsx";
import { Languages } from "lucide-react";
import { useState } from "react";
import { useLocale } from "@/lib/i18n/locale-context";
import type { Locale } from "@/lib/i18n";

const OPTIONS: { value: Locale; labelKey: "language.en" | "language.fr" }[] = [
  { value: "en", labelKey: "language.en" },
  { value: "fr", labelKey: "language.fr" },
];

export function LanguageSwitcher({
  compact = false,
  className,
}: {
  compact?: boolean;
  className?: string;
}) {
  const { locale, setLocale, t } = useLocale();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onChange(next: Locale) {
    if (next === locale || busy) return;
    setBusy(true);
    setError(null);
    try {
      await setLocale(next);
    } catch {
      setError(t("settings.languageFailed"));
    } finally {
      setBusy(false);
    }
  }

  if (compact) {
    return (
      <div className={clsx("inline-flex items-center gap-1 rounded-xl border bg-surface/70 p-1", className)}>
        {OPTIONS.map((opt) => (
          <button
            key={opt.value}
            type="button"
            disabled={busy}
            onClick={() => void onChange(opt.value)}
            aria-pressed={locale === opt.value}
            className={clsx(
              "rounded-lg px-2.5 py-1.5 text-xs font-semibold uppercase tracking-wide transition",
              locale === opt.value ? "bg-cyan/20 text-cyan" : "text-muted hover:text-fg",
            )}
          >
            {opt.value}
          </button>
        ))}
      </div>
    );
  }

  return (
    <div className={clsx("space-y-2", className)}>
      <div className="flex items-center gap-2 text-sm font-medium text-fg">
        <Languages size={16} className="text-cyan" aria-hidden="true" />
        {t("language.label")}
      </div>
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("language.switchTo")}>
        {OPTIONS.map((opt) => (
          <button
            key={opt.value}
            type="button"
            disabled={busy}
            onClick={() => void onChange(opt.value)}
            aria-pressed={locale === opt.value}
            className={clsx(
              "rounded-xl border px-4 py-2 text-sm font-medium transition",
              locale === opt.value
                ? "border-cyan/50 bg-cyan/15 text-cyan"
                : "border-white/10 bg-bg/40 text-muted hover:border-cyan/30 hover:text-fg",
            )}
          >
            {t(opt.labelKey)}
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
