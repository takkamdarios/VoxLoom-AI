import { describe, expect, it } from "vitest";
import { translate } from "@/lib/i18n";
import {
  canEditPermissions,
  changedPermissions,
  isDeleteAction,
  PERMISSION_GROUPS,
  PERMISSION_KEYS,
} from "./permission-groups";

describe("permission groups", () => {
  it("has the four prompt groups in order", () => {
    expect(PERMISSION_GROUPS.map((g) => g.id)).toEqual(["read", "content", "community", "media"]);
    expect(translate("en", PERMISSION_GROUPS[0].titleKey)).toBe("Read & monitor");
    expect(translate("en", PERMISSION_GROUPS[3].titleKey)).toBe("Media & insights");
  });

  it("never contains a delete action", () => {
    expect(PERMISSION_KEYS.some(isDeleteAction)).toBe(false);
    expect(PERMISSION_KEYS.some((k) => /delete|remove|destroy/i.test(k))).toBe(false);
    expect(isDeleteAction("delete_post")).toBe(true);
    expect(isDeleteAction(" Delete_Comment ")).toBe(true);
  });

  it("lists each of the 19 grantable actions exactly once", () => {
    expect(PERMISSION_KEYS).toHaveLength(19);
    expect(new Set(PERMISSION_KEYS).size).toBe(19);
  });

  it("has a label in both locales for every action and group", () => {
    for (const locale of ["en", "fr"] as const) {
      for (const g of PERMISSION_GROUPS) {
        expect(translate(locale, g.titleKey)).not.toBe(g.titleKey);
        for (const key of g.keys) {
          const k = `permissions.action.${key}`;
          expect(translate(locale, k)).not.toBe(k);
        }
      }
    }
  });

  it("diffs only changed grantable keys", () => {
    const saved = { read_posts: true, create_posts: true, delete_post: true };
    const draft = { read_posts: false, create_posts: true, delete_post: false };
    expect(changedPermissions(saved, draft)).toEqual({ read_posts: false });
  });

  it("allows only owners and admins to edit", () => {
    expect(canEditPermissions("owner")).toBe(true);
    expect(canEditPermissions("Admin")).toBe(true);
    expect(canEditPermissions("member")).toBe(false);
    expect(canEditPermissions("viewer")).toBe(false);
    expect(canEditPermissions(null)).toBe(false);
  });
});
