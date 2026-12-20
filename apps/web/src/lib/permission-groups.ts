/**
 * Grantable agent actions, grouped for the Permissions page. Mirrors `ACTION_KEYS` in
 * services/api/app/models/permission.py. There are deliberately NO delete actions: agents can never delete
 * posts, comments or messages, and the API rejects any such key.
 */
export interface PermissionGroup {
  id: "read" | "content" | "community" | "media";
  /** i18n key for the group heading. */
  titleKey: string;
  keys: readonly string[];
}

export const PERMISSION_GROUPS: readonly PermissionGroup[] = [
  {
    id: "read",
    titleKey: "permissions.group.read",
    keys: ["read_posts", "read_comments", "read_messages", "view_analytics", "access_account_details"],
  },
  {
    id: "content",
    titleKey: "permissions.group.content",
    keys: [
      "create_drafts",
      "create_posts",
      "edit_drafts",
      "edit_published_posts",
      "schedule_posts",
      "publish_approved_posts",
    ],
  },
  {
    id: "community",
    titleKey: "permissions.group.community",
    keys: ["create_comments", "edit_own_comments", "reply_to_comments", "draft_replies", "respond_to_messages"],
  },
  {
    id: "media",
    titleKey: "permissions.group.media",
    keys: ["generate_edit_media", "sync_insights", "create_reports"],
  },
] as const;

export const PERMISSION_KEYS: readonly string[] = PERMISSION_GROUPS.flatMap((g) => g.keys);

/** Mirrors the server's `is_delete_action`. */
export function isDeleteAction(key: string): boolean {
  return key.trim().toLowerCase().includes("delete");
}

/** Keys changed between a saved snapshot and a draft — only grantable (non-delete) keys are ever diffed. */
export function changedPermissions(
  saved: Record<string, boolean>,
  draft: Record<string, boolean>,
): Record<string, boolean> {
  const out: Record<string, boolean> = {};
  for (const key of PERMISSION_KEYS) {
    if (isDeleteAction(key)) continue;
    if (key in draft && draft[key] !== saved[key]) out[key] = draft[key];
  }
  return out;
}

/** Owner / admin may edit permissions; every other role is read-only. */
export function canEditPermissions(role: string | null | undefined): boolean {
  const r = (role ?? "").toLowerCase();
  return r === "owner" || r === "admin";
}
