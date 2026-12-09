import { describe, expect, it } from "vitest";

import { cad, daysUntil, greeting, monthLabel, percent, toNumber } from "./format";

describe("cad", () => {
  it("formats the QA checklist's sample total with cents", () => {
    expect(cad("60.00")).toBe("$60.00");
    expect(cad("1234.5")).toBe("$1,234.50");
  });

  it("uses a true minus sign for money out and a plus only when asked", () => {
    expect(cad("-50.00")).toBe("−$50.00");
    expect(cad("10.00", { signed: true })).toBe("+$10.00");
    expect(cad("10.00")).toBe("$10.00");
  });

  it("treats missing or malformed amounts as zero instead of NaN", () => {
    expect(cad(null)).toBe("$0.00");
    expect(toNumber("abc")).toBe(0);
  });
});

describe("dates and labels", () => {
  it("counts whole days to a date, ignoring the time of day", () => {
    expect(daysUntil("2026-12-28", new Date(2026, 11, 6, 23, 30))).toBe(22);
  });

  it("names months in Canadian English", () => {
    expect(monthLabel("2026-11")).toBe("November 2026");
    expect(monthLabel("2026-11", true)).toBe("Nov");
  });

  it("greets by time of day", () => {
    expect(greeting("Alex", new Date(2026, 0, 1, 9))).toBe("Good morning, Alex");
    expect(greeting("", new Date(2026, 0, 1, 20))).toBe("Good evening");
  });

  it("formats shares as percentages", () => {
    expect(percent(0.885)).toBe("89%");
    expect(percent(0.3612, 1)).toBe("36.1%");
  });
});
