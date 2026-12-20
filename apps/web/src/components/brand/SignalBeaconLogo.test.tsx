import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { BeaconLoader } from "./BeaconLoader";
import { SignalBeaconLogo } from "./SignalBeaconLogo";

describe("SignalBeaconLogo", () => {
  it("renders a diamond and four echo arcs", () => {
    const { container } = render(<SignalBeaconLogo showWordmark />);
    expect(screen.getByRole("img", { name: "VoxLoom AI" })).toBeInTheDocument();
    expect(container.querySelectorAll("path")).toHaveLength(5);
    expect(screen.getByText("VoxLoom")).toBeInTheDocument();
  });

  it("uses brand colours", () => {
    const { container } = render(<SignalBeaconLogo />);
    expect(container.querySelector('path[fill="#10E59A"]')).not.toBeNull();
    expect(container.querySelectorAll('path[stroke="#00D9DA"]')).toHaveLength(4);
  });
});

describe("BeaconLoader", () => {
  it("is an accessible status", () => {
    render(<BeaconLoader label="Loading agents" />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading agents");
  });
});
