"use client";

import { X } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { createPortal } from "react-dom";
import { PasswordField } from "@/components/ui/PasswordField";
import { useT } from "@/lib/i18n/locale-context";
import type { Connection, CredentialField } from "@/lib/types";

type Props = {
  open: boolean;
  providers: Connection[];
  busy?: boolean;
  error?: string | null;
  onClose: () => void;
  onSave: (providerKey: string, fields: Record<string, string>) => Promise<void>;
};

/** Owner/admin: paste VoxLoom platform OAuth apps once. Creators never see this. */
export function PlatformAppsModal({ open, providers, busy, error, onClose, onSave }: Props) {
  const t = useT();
  const titleId = useId();
  const [active, setActive] = useState(0);
  const [values, setValues] = useState<Record<string, string>>({});
  const [mounted, setMounted] = useState(false);

  const current = providers[active] ?? providers[0];
  const fields: CredentialField[] = current?.platform_oauth_fields?.length
    ? current.platform_oauth_fields
    : [];

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!open) return;
    setActive(0);
    setValues({});
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !busy) onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
    };
  }, [open, busy, onClose]);

  useEffect(() => {
    setValues({});
  }, [active]);

  if (!open || !mounted || !current) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned: Record<string, string> = {};
    for (const [k, v] of Object.entries(values)) {
      const text = v.trim();
      if (text) cleaned[k] = text;
    }
    await onSave(current.provider_key, cleaned);
  };

  return createPortal(
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-4" role="presentation">
      <button
        type="button"
        className="absolute inset-0 bg-black/70 backdrop-blur-sm"
        aria-label={t("connections.cancel")}
        onClick={() => {
          if (!busy) onClose();
        }}
      />
      <form
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onSubmit={(e) => void submit(e)}
        className="relative z-10 flex max-h-[min(90vh,640px)] w-full max-w-lg flex-col overflow-hidden rounded-2xl border border-border bg-bg shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
          <div>
            <h2 id={titleId} className="text-lg font-semibold text-fg">
              {t("connections.platformSetupTitle")}
            </h2>
            <p className="mt-1 text-sm text-muted">{t("connections.platformSetupHelp")}</p>
          </div>
          <button
            type="button"
            className="rounded-lg p-1.5 text-muted transition hover:bg-surface-2 hover:text-fg"
            disabled={busy}
            onClick={onClose}
            aria-label={t("connections.cancel")}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <div className="flex gap-1 overflow-x-auto border-b border-border px-3 pt-2">
          {providers.map((p, i) => (
            <button
              key={p.provider_key}
              type="button"
              disabled={busy}
              onClick={() => setActive(i)}
              className={
                "shrink-0 rounded-t-lg px-3 py-2 text-sm transition " +
                (i === active
                  ? "bg-surface-2 font-medium text-fg"
                  : "text-muted hover:text-fg")
              }
            >
              {p.name}
              {p.live_connect_available ? (
                <span className="ml-1.5 text-[10px] uppercase tracking-wide text-emerald">OK</span>
              ) : null}
            </button>
          ))}
        </div>

        <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
          <p className="text-xs text-muted">
            {t("connections.platformSetupProviderHint", { provider: current.name })}
          </p>
          {fields.map((field) =>
            field.secret ? (
              <PasswordField
                key={field.key}
                label={field.label}
                name={field.key}
                autoComplete="off"
                placeholder={field.placeholder || undefined}
                value={values[field.key] ?? ""}
                disabled={busy}
                onChange={(e) => setValues((v) => ({ ...v, [field.key]: e.target.value }))}
              />
            ) : (
              <div key={field.key}>
                <label htmlFor={`plat-${field.key}`} className="vl-label">
                  {field.label}
                </label>
                <input
                  id={`plat-${field.key}`}
                  type="text"
                  autoComplete="off"
                  className="vl-input"
                  placeholder={field.placeholder || undefined}
                  value={values[field.key] ?? ""}
                  disabled={busy}
                  onChange={(e) => setValues((v) => ({ ...v, [field.key]: e.target.value }))}
                />
              </div>
            ),
          )}
          {error && (
            <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger" role="alert">
              {error}
            </p>
          )}
        </div>

        <div className="flex justify-end gap-2 border-t border-border px-5 py-3">
          <button type="button" className="vl-btn-ghost" disabled={busy} onClick={onClose}>
            {t("connections.cancel")}
          </button>
          <button type="submit" className="vl-btn-primary" disabled={busy}>
            {busy ? t("connections.working") : t("connections.platformSetupSave")}
          </button>
        </div>
      </form>
    </div>,
    document.body,
  );
}
