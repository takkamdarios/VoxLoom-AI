"use client";

import { Loader } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { PasswordField } from "@/components/ui/PasswordField";
import { api } from "@/lib/api";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import { resolveWorkspaceId, setStoredWorkspaceId } from "@/lib/workspace-storage";

export default function RegisterPage() {
  const router = useRouter();
  const t = useT();
  const { locale } = useLocale();
  const [displayName, setDisplayName] = useState("");
  const [workspaceName, setWorkspaceName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const passwordOk = password.length >= 8;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!passwordOk) {
      setError("Password must be at least 8 characters.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      let timezone: string | undefined;
      try {
        timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
      } catch {
        timezone = undefined;
      }
      const me = await api.register({
        email: email.trim(),
        password,
        display_name: displayName.trim(),
        workspace_name: workspaceName.trim(),
        timezone,
        locale,
      });
      // A brand-new account starts in its own (non-demo) workspace.
      setStoredWorkspaceId(null);
      resolveWorkspaceId(me.workspaces);
      router.replace("/overview");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
      setBusy(false);
    }
  }

  return (
    <div className="vl-card p-7">
      <h1 className="text-xl font-bold tracking-tight">{t("auth.register")}</h1>
      <p className="mt-1 text-sm text-muted">{t("auth.disclaimer")}</p>

      <form onSubmit={onSubmit} className="mt-6 space-y-4" noValidate>
        <div>
          <label htmlFor="display_name" className="vl-label">{t("auth.displayName")}</label>
          <input id="display_name" required autoComplete="name" className="vl-input" value={displayName} onChange={(e) => setDisplayName(e.target.value)} disabled={busy} />
        </div>
        <div>
          <label htmlFor="workspace_name" className="vl-label">{t("auth.workspaceName")}</label>
          <input id="workspace_name" required className="vl-input" value={workspaceName} onChange={(e) => setWorkspaceName(e.target.value)} placeholder="Acme Studio" disabled={busy} />
        </div>
        <div>
          <label htmlFor="email" className="vl-label">{t("auth.email")}</label>
          <input id="email" type="email" required autoComplete="email" className="vl-input" value={email} onChange={(e) => setEmail(e.target.value)} disabled={busy} />
        </div>
        <PasswordField
          id="password"
          label={t("auth.password")}
          required
          minLength={8}
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          disabled={busy}
          hint="8+"
          showLabel={t("auth.showPassword")}
          hideLabel={t("auth.hidePassword")}
        />

        {error && (
          <p role="alert" className="rounded-xl border border-danger/30 bg-danger/10 px-3 py-2 text-sm text-danger">
            {error}
          </p>
        )}

        <button type="submit" className="vl-btn-primary w-full" disabled={busy || !displayName || !workspaceName || !email || !password}>
          {busy && <Loader size={16} className="animate-spin" aria-hidden="true" />}
          {busy ? t("auth.registering") : t("auth.register")}
        </button>
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        {t("auth.alreadyHaveAccount")}{" "}
        <Link href="/login" className="font-semibold text-cyan hover:underline">
          {t("auth.signIn")}
        </Link>
      </p>
    </div>
  );
}
