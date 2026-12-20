"use client";

import clsx from "clsx";
import { Moon, Palette, Sun } from "lucide-react";
import { useT } from "@/lib/i18n/locale-context";
import { THEMES, type ThemeId } from "@/lib/theme";
import { useTheme } from "@/lib/theme/theme-context";

const ICONS: Record<ThemeId, typeof Moon> = {
  dark: Moon,
  light: Sun,
  gold: Palette,
};

const LABEL_KEYS: Record<ThemeId, string> = {
  dark: "theme.dark",
  light: "theme.light",
  gold: "theme.gold",
};

export function ThemeSwitcher({
  compact = false,
  className,
}: {
  compact?: boolean;
  className?: string;
}) {
  const { theme, setTheme } = useTheme();
  const t = useT();

  if (compact) {
    return (
      <div
        className={clsx("inline-flex items-center gap-1 rounded-xl border bg-surface/70 p-1", className)}
        role="group"
        aria-label={t("theme.switchTo")}
      >
        {THEMES.map((id) => {
          const Icon = ICONS[id];
          return (
            <button
              key={id}
              type="button"
              onClick={() => setTheme(id)}
              aria-pressed={theme === id}
              title={t(LABEL_KEYS[id])}
              className={clsx(
                "rounded-lg p-1.5 transition",
                theme === id ? "bg-cyan/20 text-cyan" : "text-muted hover:text-fg",
              )}
            >
              <Icon size={14} aria-hidden="true" />
              <span className="sr-only">{t(LABEL_KEYS[id])}</span>
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div className={clsx("space-y-2", className)}>
      <div className="flex items-center gap-2 text-sm font-medium text-fg">
        <Palette size={16} className="text-cyan" aria-hidden="true" />
        {t("theme.label")}
      </div>
      <div className="grid gap-2 sm:grid-cols-3" role="group" aria-label={t("theme.switchTo")}>
        {THEMES.map((id) => {
          const Icon = ICONS[id];
          const selected = theme === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => setTheme(id)}
              aria-pressed={selected}
              className={clsx(
                "flex flex-col items-start gap-2 rounded-xl border px-3 py-3 text-left transition",
                selected
                  ? "border-cyan/50 bg-cyan/15 text-fg"
                  : "border-border bg-bg/40 text-muted hover:border-cyan/30 hover:text-fg",
              )}
            >
              <span className="flex items-center gap-2 text-sm font-semibold">
                <Icon size={15} aria-hidden="true" />
                {t(LABEL_KEYS[id])}
              </span>
              <span className="text-xs opacity-80">{t(`theme.${id}Help`)}</span>
              <span
                className={clsx(
                  "mt-1 flex h-2 w-full overflow-hidden rounded-full",
                  id === "dark" && "bg-gradient-to-r from-[#090E18] via-[#00D9DA] to-[#10E59A]",
                  id === "light" && "bg-gradient-to-r from-[#F7F9FC] via-[#00B8C4] to-[#0EA5E9]",
                  id === "gold" && "bg-gradient-to-r from-[#14110C] via-[#D4AF37] to-[#F5D76E]",
                )}
                aria-hidden="true"
              />
            </button>
          );
        })}
      </div>
    </div>
  );
}
