"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api, ApiError } from "@/lib/api";
import {
  DEFAULT_LOCALE,
  normalizeLocale,
  translate,
  type Locale,
  type MessageKey,
} from "./index";
import { getStoredLocale, resolveInitialLocale, setStoredLocale } from "./locale-storage";

interface LocaleContextValue {
  locale: Locale;
  /** Local + storage only (no API). Used when hydrating from the account. */
  applyLocale: (locale: Locale) => void;
  /** Local preference + persist to account when authenticated. */
  setLocale: (locale: Locale) => Promise<void>;
  t: (key: MessageKey | string, vars?: Record<string, string | number>) => string;
  ready: boolean;
}

const LocaleContext = createContext<LocaleContextValue | null>(null);

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(DEFAULT_LOCALE);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    setLocaleState(resolveInitialLocale());
    setReady(true);
  }, []);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.lang = locale;
    }
  }, [locale]);

  const applyLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    setStoredLocale(next);
  }, []);

  const setLocale = useCallback(
    async (next: Locale) => {
      applyLocale(next);
      try {
        await api.updateLocale(next);
      } catch (err) {
        if (err instanceof ApiError && (err.status === 401 || err.status === 0)) return;
        throw err;
      }
    },
    [applyLocale],
  );

  const t = useCallback(
    (key: MessageKey | string, vars?: Record<string, string | number>) => translate(locale, key, vars),
    [locale],
  );

  const value = useMemo(
    () => ({ locale, applyLocale, setLocale, t, ready }),
    [locale, applyLocale, setLocale, t, ready],
  );

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

/** Sync account locale into the UI when the user has no explicit stored preference. */
export function AuthLocaleBridge({ userLocale }: { userLocale?: string | null }) {
  const { applyLocale } = useLocale();
  useEffect(() => {
    if (!userLocale) return;
    if (getStoredLocale()) return;
    applyLocale(normalizeLocale(userLocale));
  }, [userLocale, applyLocale]);
  return null;
}

export function useLocale(): LocaleContextValue {
  const ctx = useContext(LocaleContext);
  if (!ctx) throw new Error("useLocale must be used within LocaleProvider");
  return ctx;
}

export function useT() {
  return useLocale().t;
}

export { DEFAULT_LOCALE };
