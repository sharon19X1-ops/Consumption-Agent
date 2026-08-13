import { describe, expect, it } from "vitest";
import { num, usd } from "../format.js";

describe("usd", () => {
  it("formats numbers as USD with two decimals", () => {
    expect(usd(0)).toBe("$0.00");
    expect(usd(12.5)).toBe("$12.50");
    expect(usd(1234.567)).toBe("$1,234.57");
  });

  it("renders an em dash for null/undefined", () => {
    expect(usd(null)).toBe("—");
    expect(usd(undefined)).toBe("—");
  });
});

describe("num", () => {
  it("groups thousands and coerces falsy to 0", () => {
    expect(num(1200)).toBe("1,200");
    expect(num(null)).toBe("0");
    expect(num(undefined)).toBe("0");
  });
});
