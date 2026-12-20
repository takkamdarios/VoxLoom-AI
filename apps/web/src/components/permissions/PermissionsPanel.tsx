"use client";

import { Lock, ShieldOff } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { BeaconLoader } from "@/components/brand/BeaconLoader";
import { Badge, Card, ErrorState, PageHeader } from "@/components/ui/primitives";
import { ApiError, api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { hasConnectionRecord } from "@/lib/connection-status";
import { useT } from "@/lib/i18n/locale-context";
import { canEditPermissions, changedPermissions, PERMISSION_GROUPS } from "@/lib/permission-groups";
import type { PermissionsState } from "@/lib/types";
import { useApiResource } from "@/lib/use-api-resource";

type Notice = { tone: "ok" | "error"; text: string; conflict?: boolean } | null;

const WORKSPACE_DEFAULT = "";

export function PermissionsPanel() {
  const t = useT();
  const { workspace, workspaceId } = useAuth();
  const params = useSearchParams();
  const [scope, setScope] = useState<string>(params.get("connection") ?? WORKSPACE_DEFAULT);
  const canEdit = canEditPermissions(workspace?.role);

  const conns = useApiResource((ws, signal) => api.connections(ws, signal));
  const accounts = useMemo(() => (conns.data ?? []).filter((c) => hasConnectionRecord(c)), [conns.data]);

  // A connection id from the URL that is not (or no longer) in this workspace falls back to the default scope.
  const scopeValid = scope === WORKSPACE_DEFAULT || conns.data === null || accounts.some((c) => c.id === scope);
  const activeScope = scopeValid ? scope : WORKSPACE_DEFAULT;

  const perms = useApiResource(
    (ws, signal) => api.permissions(activeScope || null, ws, signal),
    [activeScope],
  );

  const [server, setServer] = useState<PermissionsState | null>(null);
  const [draft, setDraft] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  // Never show or save another scope's data while a new scope is still loading.
  const view = server && (server.connection_id ?? WORKSPACE_DEFAULT) === activeScope ? server : null;

  useEffect(() => {
    setServer(perms.data);
    setDraft(perms.data?.permissions ?? {});
    setNotice(null);
  }, [perms.data]);

  const changes = useMemo(() => (view ? changedPermissions(view.permissions, draft) : {}), [view, draft]);
  const dirty = Object.keys(changes).length > 0;

  async function onSave() {
    if (!view || !dirty || !canEdit) return;
    setSaving(true);
    setNotice(null);
    try {
      const res = await api.savePermissions(
        { connection_id: activeScope || null, permissions: changes, expected_version: view.version },
        workspaceId ?? undefined,
      );
      setServer(res);
      setDraft(res.permissions);
      setNotice({ tone: "ok", text: t("permissions.saved", { version: res.version }) });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setNotice({ tone: "error", text: t("permissions.conflict"), conflict: true });
      } else if (err instanceof ApiError && err.status === 403) {
        setNotice({ tone: "error", text: t("permissions.forbidden") });
      } else {
        setNotice({ tone: "error", text: err instanceof ApiError ? err.message : t("permissions.saveFailed") });
      }
    } finally {
      setSaving(false);
    }
  }

  function onReset() {
    if (view) setDraft(view.permissions);
    setNotice(null);
  }

  const selectedLabel = activeScope
    ? (accounts.find((c) => c.id === activeScope)?.name ?? t("permissions.scopeConnection"))
    : t("permissions.scopeDefault");

  return (
    <>
      <PageHeader
        title={t("nav.permissions")}
        description={t("nav.permissionsDesc")}
        badge={
          view ? (
            <Badge tone="neutral" className="tabular-nums">
              {view.version === 0 ? t("permissions.versionDefaults") : t("permissions.version", { version: view.version })}
            </Badge>
          ) : undefined
        }
      />

      <p className="mb-4 flex items-start gap-2 rounded-xl border border-danger/25 bg-danger/5 px-4 py-3 text-sm text-muted">
        <ShieldOff size={16} className="mt-0.5 shrink-0 text-danger" aria-hidden="true" />
        <span>{t("permissions.noDelete")}</span>
      </p>

      <Card className="mb-4 flex flex-wrap items-end gap-4 p-4">
        <div className="min-w-[14rem] flex-1">
          <label htmlFor="perm-scope" className="vl-label">{t("permissions.scopeLabel")}</label>
          <select
            id="perm-scope"
            className="vl-input"
            value={activeScope}
            onChange={(e) => setScope(e.target.value)}
            disabled={saving}
          >
            <option value={WORKSPACE_DEFAULT}>{t("permissions.scopeDefault")}</option>
            {accounts.map((c) => (
              <option key={c.id} value={c.id ?? ""}>
                {c.name}
                {c.display_name && c.display_name !== c.name ? ` — ${c.display_name}` : ""}
                {c.is_mock ? ` (${t("connections.legacyMock")})` : ""}
              </option>
            ))}
          </select>
          <p className="mt-1.5 text-xs text-muted">
            {activeScope ? t("permissions.scopeConnectionHelp") : t("permissions.scopeDefaultHelp")}
          </p>
        </div>
        {!canEdit && (
          <Badge tone="amber">
            <Lock size={11} aria-hidden="true" /> {t("permissions.readOnly")}
          </Badge>
        )}
      </Card>

      {conns.error && <p className="mb-4 text-sm text-muted">{t("permissions.accountsFailed")}</p>}

      {perms.loading && !view && <BeaconLoader fullscreen label={t("permissions.loading")} />}
      {perms.error && <ErrorState error={perms.error} onRetry={perms.reload} />}

      {view && !perms.error && (
        <>
          {!canEdit && <p className="mb-4 text-sm text-muted">{t("permissions.readOnlyHelp")}</p>}
          <div className="grid gap-4 lg:grid-cols-2">
            {PERMISSION_GROUPS.map((group) => (
              <Card as="section" key={group.id} className="p-5">
                <fieldset disabled={!canEdit || saving} className="min-w-0">
                  <legend className="mb-3 text-sm font-semibold uppercase tracking-[0.14em] text-violet">
                    {t(group.titleKey)}
                  </legend>
                  <ul className="space-y-1.5">
                    {group.keys.map((key) => {
                      const checked = draft[key] ?? view.permissions[key] ?? false;
                      const changed = key in changes;
                      const source = view.sources[key];
                      return (
                        <li key={key}>
                          <label className="flex cursor-pointer items-start gap-3 rounded-xl px-2 py-1.5 text-sm transition hover:bg-bg/50 has-[:disabled]:cursor-default">
                            <input
                              type="checkbox"
                              className="mt-0.5 h-4 w-4 shrink-0 accent-[rgb(var(--vl-cyan))]"
                              checked={checked}
                              onChange={(e) => setDraft((d) => ({ ...d, [key]: e.target.checked }))}
                            />
                            <span className="min-w-0 flex-1">
                              <span className="block">{t(`permissions.action.${key}`)}</span>
                              <span className="block text-xs text-muted">
                                {changed ? t("permissions.unsaved") : sourceLabel(t, source)}
                              </span>
                            </span>
                          </label>
                        </li>
                      );
                    })}
                  </ul>
                </fieldset>
              </Card>
            ))}
          </div>

          <div className="mt-5 flex flex-wrap items-center gap-3">
            {canEdit && (
              <>
                <button type="button" className="vl-btn-primary" onClick={onSave} disabled={!dirty || saving}>
                  {saving ? t("permissions.saving") : t("common.save")}
                </button>
                <button type="button" className="vl-btn-ghost" onClick={onReset} disabled={!dirty || saving}>
                  {t("permissions.reset")}
                </button>
              </>
            )}
            <span className="text-xs text-muted">{t("permissions.editing", { scope: selectedLabel })}</span>
            <div aria-live="polite" className="min-h-[1.25rem]">
              {notice && (
                <p
                  role={notice.tone === "error" ? "alert" : undefined}
                  className={notice.tone === "ok" ? "text-sm text-emerald" : "text-sm text-danger"}
                >
                  {notice.text}
                  {notice.conflict && (
                    <button type="button" className="ml-2 underline" onClick={perms.reload}>
                      {t("common.retry")}
                    </button>
                  )}
                </p>
              )}
            </div>
          </div>
        </>
      )}
    </>
  );
}

function sourceLabel(t: ReturnType<typeof useT>, source: string | undefined): string {
  switch (source) {
    case "connection":
      return t("permissions.source.connection");
    case "workspace_default":
      return t("permissions.source.workspace_default");
    case "system_default":
      return t("permissions.source.system_default");
    default:
      return "";
  }
}
