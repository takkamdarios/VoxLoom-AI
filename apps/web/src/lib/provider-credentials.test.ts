import { describe, expect, it } from "vitest";
import {
  credentialFieldsFor,
  isOAuthOneClick,
  missingCredentialNames,
} from "./provider-credentials";

describe("missingCredentialNames", () => {
  it("never exposes social/operator env names in the influencer UI", () => {
    expect(
      missingCredentialNames({
        provider_key: "tiktok",
        missing_credentials: ["TIKTOK_CLIENT_KEY"],
      }),
    ).toEqual([]);
    expect(missingCredentialNames({ provider_key: "whatsapp" })).toEqual([]);
  });

  it("prefers API missing_credentials for BYOK tools", () => {
    expect(
      missingCredentialNames({
        provider_key: "openai",
        missing_credentials: ["OPENAI_API_KEY"],
      }),
    ).toEqual(["OPENAI_API_KEY"]);
  });

  it("falls back to catalog env names for BYOK when API omits the list", () => {
    expect(missingCredentialNames({ provider_key: "openai" })).toEqual(["OPENAI_API_KEY"]);
  });
});

describe("credentialFieldsFor", () => {
  it("never exposes Client Key forms for social OAuth", () => {
    expect(credentialFieldsFor({ provider_key: "tiktok" })).toEqual([]);
    expect(
      credentialFieldsFor({
        provider_key: "tiktok",
        credential_fields: [{ key: "TIKTOK_CLIENT_KEY", label: "Client Key", secret: false }],
      }),
    ).toEqual([]);
  });

  it("keeps API key form for OpenAI", () => {
    expect(credentialFieldsFor({ provider_key: "openai" }).map((f) => f.key)).toEqual(["OPENAI_API_KEY"]);
  });

  it("keeps WhatsApp without BYOK fields", () => {
    expect(credentialFieldsFor({ provider_key: "whatsapp" })).toEqual([]);
  });
});

describe("isOAuthOneClick", () => {
  it("marks social networks as one-click", () => {
    expect(isOAuthOneClick("tiktok")).toBe(true);
    expect(isOAuthOneClick("openai")).toBe(false);
  });
});
