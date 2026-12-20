import { describe, expect, it } from "vitest";
import { checkApiCompat, EXPECTED_API_CONTRACT_VERSION } from "./api-contract";

describe("checkApiCompat", () => {
  it("accepts the expected contract version", () => {
    expect(checkApiCompat({ api_contract_version: EXPECTED_API_CONTRACT_VERSION })).toEqual({ ok: true });
  });

  it("blocks when the version is missing (stale API)", () => {
    expect(checkApiCompat({})).toMatchObject({ ok: false, reason: "missing" });
    expect(checkApiCompat(null)).toMatchObject({ ok: false, reason: "missing" });
  });

  it("blocks on a different version", () => {
    expect(checkApiCompat({ api_contract_version: "1999-01-01" })).toMatchObject({
      ok: false,
      reason: "mismatch",
      actual: "1999-01-01",
    });
  });
});
