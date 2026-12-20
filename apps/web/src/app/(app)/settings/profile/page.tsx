"use client";

import Link from "next/link";
import { useEffect, useMemo, useState, type FormEvent } from "react";
import { PasswordField } from "@/components/ui/PasswordField";
import { Badge, Card, PageHeader } from "@/components/ui/primitives";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useLocale, useT } from "@/lib/i18n/locale-context";
import { normalizeLocale } from "@/lib/i18n";

type Notice = { tone: "ok" | "error"; text: string } | null;

const FALLBACK_TIMEZONES = ["UTC", "Europe/Paris", "Europe/London", "America/New_York", "America/Los_Angeles", "Asia/Tokyo"];

function timezoneOptions(extra: string[]): string[] {
  let all: string[] = [];
  try {
    const sv = (Intl as unknown as { supportedValuesOf?: (k: string) => string[] }).supportedValuesOf;
    if (sv) all = sv("timeZone");
  } catch {
    /* older runtimes */
  }
  if (all.length === 0) all = FALLBACK_TIMEZONES;
  return Array.from(new Set([...extra.filter(Boolean), ...all]));
}

export default function ProfilePage() {
  const { user, workspace, applyUser } = useAuth();
  const { locale, applyLocale } = useLocale();
  const t = useT();

  const [displayName, setDisplayName] = useState("");
  const [profileLocale, setProfileLocale] = useState<"en" | "fr">("en");
  // "" => follow the workspace timezone (sent as null).
  const [timezone, setTimezone] = useState("");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);

  useEffect(() => {
    if (!user) return;
    setDisplayName(user.display_name);
    setProfileLocale(normalizeLocale(user.locale));
    setTimezone(user.timezone ?? "");
  }, [user]);

  const zones = useMemo(() => timezoneOptions([user?.timezone ?? "", workspace?.timezone ?? ""]), [user?.timezone, workspace?.timezone]);

  const dirty =
    !!user &&
    (displayName.trim() !== user.display_name ||
      profileLocale !== normalizeLocale(user.locale) ||
      (timezone || null) !== (user.timezone ?? null));

  async function onSave(e: FormEvent) {
    e.preventDefault();
    if (!user || !dirty) return;
    const name = displayName.trim();
    if (!name) {
      setNotice({ tone: "error", text: t("profile.nameRequired") });
      return;
    }
    setSaving(true);
    setNotice(null);
    try {
      const updated = await api.updateProfile({
        display_name: name,
        locale: profileLocale,
        timezone: timezone || null,
      });
      applyUser(updated);
      if (normalizeLocale(updated.locale) !== locale) applyLocale(normalizeLocale(updated.locale));
      setNotice({ tone: "ok", text: t("profile.saved") });
    } catch (err) {
      setNotice({ tone: "error", text: err instanceof ApiError ? err.message : t("profile.saveFailed") });
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader title={t("profile.title")} description={t("profile.description")} />
      <div className="grid max-w-5xl gap-4 lg:grid-cols-2">
        <Card as="section" className="p-5 lg:col-span-2">
          <h2 className="mb-4 text-base font-semibold">{t("profile.detailsTitle")}</h2>
          <form onSubmit={onSave} className="grid gap-4 sm:grid-cols-2" noValidate>
            <div className="sm:col-span-2">
              <label htmlFor="pf-name" className="vl-label">{t("auth.displayName")}</label>
              <input
                id="pf-name"
                className="vl-input"
                value={displayName}
                maxLength={200}
                onChange={(e) => setDisplayName(e.target.value)}
                disabled={saving}
                autoComplete="name"
              />
            </div>
            <div>
              <label htmlFor="pf-locale" className="vl-label">{t("settings.locale")}</label>
              <select
                id="pf-locale"
                className="vl-input"
                value={profileLocale}
                onChange={(e) => setProfileLocale(e.target.value === "fr" ? "fr" : "en")}
                disabled={saving}
              >
                <option value="en">{t("language.en")}</option>
                <option value="fr">{t("language.fr")}</option>
              </select>
            </div>
            <div>
              <label htmlFor="pf-tz" className="vl-label">{t("settings.timezone")}</label>
              <select
                id="pf-tz"
                className="vl-input"
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                disabled={saving}
              >
                <option value="">{t("profile.timezoneWorkspace", { timezone: workspace?.timezone ?? "—" })}</option>
                {zones.map((z) => (
                  <option key={z} value={z}>{z}</option>
                ))}
              </select>
            </div>
            <dl className="space-y-2 text-sm sm:col-span-2">
              <div className="flex items-center justify-between gap-4">
                <dt className="text-muted">{t("settings.email")}</dt>
                <dd className="min-w-0 truncate text-right">{user?.email ?? "—"}</dd>
              </div>
              <div className="flex items-center justify-between gap-4">
                <dt className="text-muted">{t("settings.yourRole")}</dt>
                <dd>{workspace?.role ? <Badge tone="cyan" className="capitalize">{workspace.role}</Badge> : "—"}</dd>
              </div>
            </dl>
            <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
              <button type="submit" className="vl-btn-primary" disabled={!dirty || saving}>
                {saving ? t("profile.saving") : t("common.save")}
              </button>
              <Link href="/settings" className="vl-btn-ghost">{t("profile.preferences")}</Link>
              <FormNotice notice={notice} />
            </div>
          </form>
        </Card>

        <PasswordSection />
        <EmailSection />
      </div>
    </>
  );
}

function FormNotice({ notice }: { notice: Notice }) {
  return (
    <div aria-live="polite" className="min-h-[1.25rem]">
      {notice && (
        <p
          role={notice.tone === "error" ? "alert" : undefined}
          className={notice.tone === "ok" ? "text-sm text-emerald" : "text-sm text-danger"}
        >
          {notice.text}
        </p>
      )}
    </div>
  );
}

function PasswordSection() {
  const t = useT();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [revoke, setRevoke] = useState(true);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);

  const tooShort = next.length > 0 && next.length < 8;
  const mismatch = confirm.length > 0 && confirm !== next;
  const canSubmit = current.length > 0 && next.length >= 8 && confirm === next && !busy;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setBusy(true);
    setNotice(null);
    try {
      const res = await api.changePassword({ current_password: current, new_password: next, revoke_other_sessions: revoke });
      setCurrent("");
      setNext("");
      setConfirm("");
      setNotice({
        tone: "ok",
        text: revoke
          ? t("profile.password.changedRevoked", { count: res.revoked_other_sessions ?? 0 })
          : t("profile.password.changed"),
      });
    } catch (err) {
      setNotice({ tone: "error", text: err instanceof ApiError ? err.message : t("profile.password.failed") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card as="section" className="p-5">
      <h2 className="text-base font-semibold">{t("profile.password.title")}</h2>
      <p className="mb-4 mt-1 text-sm text-muted">{t("profile.password.help")}</p>
      <form onSubmit={onSubmit} className="space-y-3" noValidate>
        <PasswordField
          id="pw-current"
          label={t("profile.password.current")}
          autoComplete="current-password"
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
          disabled={busy}
          showLabel={t("auth.showPassword")}
          hideLabel={t("auth.hidePassword")}
        />
        <PasswordField
          id="pw-new"
          label={t("profile.password.new")}
          autoComplete="new-password"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          disabled={busy}
          error={tooShort ? t("profile.password.minLength") : undefined}
          hint={!tooShort ? t("profile.password.minLength") : undefined}
          showLabel={t("auth.showPassword")}
          hideLabel={t("auth.hidePassword")}
        />
        <PasswordField
          id="pw-confirm"
          label={t("profile.password.confirm")}
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          disabled={busy}
          error={mismatch ? t("profile.password.mismatch") : undefined}
          showLabel={t("auth.showPassword")}
          hideLabel={t("auth.hidePassword")}
        />
        <label className="flex items-center gap-2 text-sm text-muted">
          <input type="checkbox" checked={revoke} onChange={(e) => setRevoke(e.target.checked)} disabled={busy} />
          {t("profile.password.revokeOthers")}
        </label>
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" className="vl-btn-primary" disabled={!canSubmit}>
            {busy ? t("profile.saving") : t("profile.password.submit")}
          </button>
          <FormNotice notice={notice} />
        </div>
      </form>
    </Card>
  );
}

function EmailSection() {
  const t = useT();
  const { user } = useAuth();
  const [newEmail, setNewEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  // Set once the API answers 501 BLOCKED_EXTERNAL: no mailer is configured, nothing was changed.
  const [blocked, setBlocked] = useState(false);

  const canSubmit = /.+@.+\..+/.test(newEmail) && password.length > 0 && !busy;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setBusy(true);
    setNotice(null);
    setBlocked(false);
    try {
      await api.changeEmail({ new_email: newEmail.trim(), current_password: password });
      setNotice({ tone: "ok", text: t("profile.email.requested") });
    } catch (err) {
      if (err instanceof ApiError && err.status === 501) {
        setBlocked(true);
      } else {
        setNotice({ tone: "error", text: err instanceof ApiError ? err.message : t("profile.email.failed") });
      }
    } finally {
      setBusy(false);
      setPassword("");
    }
  }

  return (
    <Card as="section" className="p-5">
      <h2 className="text-base font-semibold">{t("profile.email.title")}</h2>
      <p className="mb-4 mt-1 text-sm text-muted">{t("profile.email.current", { email: user?.email ?? "—" })}</p>
      <form onSubmit={onSubmit} className="space-y-3" noValidate>
        <div>
          <label htmlFor="em-new" className="vl-label">{t("profile.email.new")}</label>
          <input id="em-new" type="email" className="vl-input" autoComplete="email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} disabled={busy} />
        </div>
        <PasswordField
          id="em-pw"
          label={t("profile.password.current")}
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          disabled={busy}
          showLabel={t("auth.showPassword")}
          hideLabel={t("auth.hidePassword")}
        />
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" className="vl-btn-ghost" disabled={!canSubmit}>
            {busy ? t("profile.saving") : t("profile.email.submit")}
          </button>
          <FormNotice notice={notice} />
        </div>
        {blocked && (
          <p role="status" className="rounded-xl border border-amber/30 bg-amber/5 px-3 py-2 text-sm text-amber">
            {t("profile.email.notConfigured")}
          </p>
        )}
      </form>
    </Card>
  );
}
