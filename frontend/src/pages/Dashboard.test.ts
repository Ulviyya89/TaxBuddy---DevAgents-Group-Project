import { describe, expect, it } from "vitest";

import { surplusSentence } from "./Dashboard";

describe("surplusSentence", () => {
  it("says a deficit in plain words, without the word deficit", () => {
    expect(surplusSentence("-1362.88", true)).toBe("You spent $1,362.88 more than you earned so far this month.");
  });

  it("says a surplus in plain words for a finished month", () => {
    expect(surplusSentence("250.00", false)).toBe("You earned $250.00 more than you spent this month.");
  });

  it("handles an even month", () => {
    expect(surplusSentence("0.00", false)).toBe("You spent exactly what you earned this month.");
  });
});
