import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ConnectingBeacon } from "./ConnectingBeacon";
import { ProviderBrandIcon } from "./ProviderBrandIcon";

describe("ProviderBrandIcon", () => {
  it("renders an accessible, provider-specific glyph", () => {
    render(<ProviderBrandIcon providerKey="tiktok" />);
    expect(screen.getByRole("img", { name: "TikTok logo" })).toBeInTheDocument();
  });

  it("does not use the same glyph for every provider", () => {
    const keys = ["tiktok", "instagram", "youtube", "facebook", "openai", "whatsapp"];
    const markup = keys.map((k) => render(<ProviderBrandIcon providerKey={k} />).container.querySelector("svg")!.innerHTML);
    expect(new Set(markup).size).toBe(keys.length);
  });

  it("uses a lettermark for unknown providers and honours custom / decorative labels", () => {
    const { container, rerender } = render(<ProviderBrandIcon providerKey="acme" name="Acme" />);
    expect(screen.getByRole("img", { name: "Acme logo" })).toBeInTheDocument();
    expect(container.querySelector("text")?.textContent).toBe("A");
    rerender(<ProviderBrandIcon providerKey="acme" name="Acme" label="" />);
    expect(screen.queryByRole("img")).toBeNull();
  });
});

describe("ConnectingBeacon", () => {
  it("shows the Signal Beacon and tagline while busy", () => {
    render(<ConnectingBeacon busy delayMs={0} tagline="One connection. Your entire social world in focus." label="Testing TikTok…" />);
    expect(screen.getByRole("status")).toHaveTextContent("One connection. Your entire social world in focus.");
    expect(screen.getByRole("status")).toHaveTextContent("Testing TikTok…");
    expect(screen.getByTestId("signal-beacon-logo")).toBeInTheDocument();
  });

  it("renders nothing when idle", () => {
    render(<ConnectingBeacon busy={false} delayMs={0} tagline="x" label="y" />);
    expect(screen.queryByTestId("connecting-beacon")).toBeNull();
  });
});
