import { describe, expect, it } from "vitest";

import { daysUntil, formatDate, formatDuration, formatMoney, formatQuantity, formatUnitPrice } from "./format";

describe("formatMoney", () => {
  it("groups thousands without touching the digits", () => {
    expect(formatMoney("1234567.80", "EUR")).toBe("1,234,567.80 EUR");
    expect(formatMoney("0.1", "GBP")).toBe("0.10 GBP");
    expect(formatMoney("-1440", "USD")).toBe("-1,440.00 USD");
  });

  it("keeps amounts that floats would round", () => {
    expect(formatMoney("9007199254740993.99", "USD")).toBe("9,007,199,254,740,993.99 USD");
  });
});

describe("quantities and prices", () => {
  it("drops trailing zeros from quantities", () => {
    expect(formatQuantity("26.0000")).toBe("26");
    expect(formatQuantity("2.5000")).toBe("2.5");
    expect(formatQuantity("12")).toBe("12");
  });

  it("shows unit prices with at least two decimals and every significant one", () => {
    expect(formatUnitPrice("7.7000")).toBe("7.70");
    expect(formatUnitPrice("0.1235")).toBe("0.1235");
    expect(formatUnitPrice("450")).toBe("450.00");
  });
});

describe("dates and durations", () => {
  it("reads ISO dates without shifting them across time zones", () => {
    expect(formatDate("2026-11-03")).toBe("3 Nov 2026");
  });

  it("describes processing time", () => {
    expect(formatDuration("2026-11-28T10:00:00Z", "2026-11-28T10:00:12Z")).toBe("12 s");
    expect(formatDuration("2026-11-28T10:00:00Z", "2026-11-28T10:01:05Z")).toBe("1 min 5 s");
  });

  it("counts whole days left, rounding up", () => {
    const now = new Date("2026-11-28T12:00:00Z");
    expect(daysUntil("2026-12-05T12:00:00Z", now)).toBe(7);
    expect(daysUntil("2026-11-28T13:00:00Z", now)).toBe(1);
    expect(daysUntil("2026-11-27T12:00:00Z", now)).toBe(0);
  });
});
