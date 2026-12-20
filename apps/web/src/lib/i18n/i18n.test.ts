import { describe, expect, it } from "vitest";
import { normalizeLocale, translate } from "./index";

describe("i18n", () => {
  it("normalizes locale codes", () => {
    expect(normalizeLocale("fr-BE")).toBe("fr");
    expect(normalizeLocale("en_US")).toBe("en");
    expect(normalizeLocale("de")).toBe("en");
  });

  it("translates EN and FR nav labels", () => {
    expect(translate("en", "nav.overview")).toBe("Dashboard");
    expect(translate("fr", "nav.overview")).toBe("Tableau de bord");
    expect(translate("fr", "auth.signIn")).toBe("Connexion");
  });

  it("interpolates variables", () => {
    expect(translate("en", "agents.count", { count: 35 })).toBe("35 agents");
    expect(translate("fr", "overview.ofAvailable", { count: 5 })).toBe("sur 5 disponibles");
  });
});
