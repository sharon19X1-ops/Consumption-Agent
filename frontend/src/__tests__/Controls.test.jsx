import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import Controls, { csvHref } from "../components/Controls.jsx";

const baseProps = {
  start: "2026-06-01",
  end: "2026-06-30",
  onStart: () => {},
  onEnd: () => {},
  onRun: () => {},
  loading: false,
  providers: [
    { provider: "anthropic", configured: true },
    { provider: "gemini", configured: false },
  ],
};

describe("csvHref", () => {
  it("encodes the current window", () => {
    expect(csvHref("2026-06-01", "2026-06-30")).toBe(
      "/api/report.csv?start=2026-06-01&end=2026-06-30"
    );
  });

  it("drops the query string when no dates are set", () => {
    expect(csvHref()).toBe("/api/report.csv");
  });
});

describe("Controls", () => {
  it("renders a provider chip per provider with configured state", () => {
    render(<Controls {...baseProps} />);
    const anthropic = screen.getByText("anthropic");
    const gemini = screen.getByText("gemini");
    expect(anthropic).toHaveClass("chip", "yes");
    expect(gemini).toHaveClass("chip", "no");
  });

  it("points the CSV link at the current window", () => {
    render(<Controls {...baseProps} />);
    expect(screen.getByText("Download CSV")).toHaveAttribute(
      "href",
      "/api/report.csv?start=2026-06-01&end=2026-06-30"
    );
  });

  it("fires onRun when the button is clicked", () => {
    const onRun = vi.fn();
    render(<Controls {...baseProps} onRun={onRun} />);
    fireEvent.click(screen.getByText("Run report"));
    expect(onRun).toHaveBeenCalledOnce();
  });

  it("disables the button and shows a running label while loading", () => {
    render(<Controls {...baseProps} loading={true} />);
    const btn = screen.getByText("Running…");
    expect(btn).toBeDisabled();
  });
});
