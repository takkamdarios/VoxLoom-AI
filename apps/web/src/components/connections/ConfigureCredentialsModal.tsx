"use client";

import { X } from "lucide-react";
import { useEffect, useId, useState } from "react";
import { createPortal } from "react-dom";
import { PasswordField } from "@/components/ui/PasswordField";
import { useT } from "@/lib/i18n/locale-context";
import type { CredentialField } from "@/lib/types";

type Props = {
  open: boolean;
  providerName: string;
  fields: CredentialField[];
  busy?: boolean;
  error?: string | null;
  onClose: () => void;
  onSave: (values: Record<string, string>) => Promise<void> | void;
};

/** Modal to enter provider app/API credentials from the Connections page (never logs values). */
export function ConfigureCredentialsModal({
  open,
  providerName,
  fields,
  busy,
  error,
  onClose,
  onSave,
}: Props) {
  const t = useT();
  const titleId = useId();
  const [values, setValues] = useState<Record<string, string>>({});
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!open) return;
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

  if (!open || !mounted) return null;

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned: Record<string, string> = {};
    for (const [k, v] of Object.entries(values)) {
      const text = v.trim();
      if (text) cleaned[k] = text;
    }
    await onSave(cleaned);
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
        className="relative z-[101] flex max-h-[min(90vh,640px)] w-full max-w-md flex-col overflow-hidden rounded-2xl border border-border bg-bg shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
          <div className="min-w-0">
            <h2 id={titleId} className="font-display text-lg font-semibold text-fg">
              {t("connections.configureTitle", { provider: providerName })}
            </h2>
            <p className="mt-1 text-sm text-muted">{t("connections.configureHelp")}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={busy}
            aria-label={t("connections.cancel")}
            className="shrink-0 rounded-lg p-1.5 text-muted transition hover:bg-surface-2 hover:text-fg disabled:opacity-40"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
          {fields.map((field) =>
            field.secret ? (
              <PasswordField
                key={field.key}
                label={field.label}
                name={field.key}
                autoComplete="off"
                placeholder={field.placeholder || undefined}
                value={values[field.key] ?? ""}
                onChange={(ev) => setValues((s) => ({ ...s, [field.key]: ev.target.value }))}
                disabled={busy}
              />
            ) : (
              <div key={field.key}>
                <label htmlFor={`cred-${field.key}`} className="vl-label">
                  {field.label}
                </label>
                <input
                  id={`cred-${field.key}`}
                  className="vl-input"
                  name={field.key}
                  autoComplete="off"
                  spellCheck={false}
                  placeholder={field.placeholder || undefined}
                  value={values[field.key] ?? ""}
                  onChange={(ev) => setValues((s) => ({ ...s, [field.key]: ev.target.value }))}
                  disabled={busy}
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

        <div className="flex justify-end gap-2 border-t border-border bg-surface px-5 py-4">
          <button type="button" className="vl-btn-ghost" onClick={onClose} disabled={busy}>
            {t("connections.cancel")}
          </button>
          <button type="submit" className="vl-btn-primary" disabled={busy}>
            {busy ? t("connections.working") : t("connections.saveCredentials")}
          </button>
        </div>
      </form>
    </div>,
    document.body,
  );
}
