import { describe, expect, it } from "vitest";
import { hasConnectionRecord, healthTone, isLiveConnected, isMockAuthorized, statusTone } from "./connection-status";

describe("connection status helpers", () => {
  it("treats only authorized_read_only / verified_write as live", () => {
    expect(isLiveConnected("verified_write")).toBe(true);
    expect(isLiveConnected("authorized_read_only")).toBe(true);
    for (const s of ["mock_authorized", "expired", "failed", "revoked", "needs_permission", "connecting", "disconnected"]) {
      expect(isLiveConnected(s)).toBe(false);
    }
  });

  it("identifies mock authorization separately", () => {
    expect(isMockAuthorized("mock_authorized")).toBe(true);
    expect(isMockAuthorized("verified_write")).toBe(false);
  });

  it("never renders expired / failed / revoked / mock as green", () => {
    for (const s of ["expired", "failed", "revoked", "mock_authorized", "needs_permission"]) {
      expect(statusTone(s)).not.toBe("emerald");
    }
    expect(statusTone("verified_write")).toBe("emerald");
  });

  it("requires a stored record for management actions", () => {
    expect(hasConnectionRecord({ id: null, status: "disconnected" })).toBe(false);
    expect(hasConnectionRecord({ id: "1", status: "expired" })).toBe(true);
    expect(hasConnectionRecord({ id: "1", status: "disconnected" })).toBe(false);
  });

  it("maps health categories to tones", () => {
    expect(healthTone("ok")).toBe("cyan");
    expect(healthTone("auth_failure")).toBe("danger");
    expect(healthTone("timeout")).toBe("amber");
    expect(healthTone(null)).toBe("neutral");
  });
});
