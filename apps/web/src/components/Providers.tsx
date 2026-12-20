"use client";

import type { ReactNode } from "react";
import { ApiCompatGate } from "@/components/ApiCompatGate";
import { LocaleProvider } from "@/lib/i18n/locale-context";
import { ThemeProvider } from "@/lib/theme/theme-context";

/** Root client providers available on auth + app routes. */
export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <LocaleProvider>
        <ApiCompatGate>{children}</ApiCompatGate>
      </LocaleProvider>
    </ThemeProvider>
  );
}
