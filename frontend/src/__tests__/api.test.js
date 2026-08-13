import { afterEach, describe, expect, it, vi } from "vitest";
import { fetchReport } from "../api.js";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubFetch(impl) {
  vi.stubGlobal("fetch", vi.fn(impl));
}

describe("fetchReport", () => {
  it("builds the query string from start/end", async () => {
    stubFetch(async (url) => ({
      ok: true,
      json: async () => ({ url }),
    }));
    const body = await fetchReport({ start: "2026-06-01", end: "2026-06-30" });
    expect(body.url).toBe("/api/report?start=2026-06-01&end=2026-06-30");
  });

  it("omits the query string when no dates are given", async () => {
    stubFetch(async (url) => ({ ok: true, json: async () => ({ url }) }));
    const body = await fetchReport();
    expect(body.url).toBe("/api/report");
  });

  it("throws the API detail message on error responses", async () => {
    stubFetch(async () => ({
      ok: false,
      status: 422,
      statusText: "Unprocessable Entity",
      json: async () => ({ detail: "end must be on or after start" }),
    }));
    await expect(fetchReport({ start: "2026-06-30", end: "2026-06-01" })).rejects.toThrow(
      "end must be on or after start"
    );
  });

  it("falls back to status text when the error body is not JSON", async () => {
    stubFetch(async () => ({
      ok: false,
      status: 500,
      statusText: "Internal Server Error",
      json: async () => {
        throw new Error("not json");
      },
    }));
    await expect(fetchReport()).rejects.toThrow("500 Internal Server Error");
  });
});
