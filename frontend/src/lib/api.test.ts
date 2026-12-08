import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api, errorMessage } from "./api";

afterEach(() => vi.unstubAllGlobals());

describe("errorMessage", () => {
  it("passes a FastAPI string detail through, capitalized", () => {
    expect(errorMessage({ detail: "account not found" }, 404)).toBe("Account not found");
  });

  it("turns Pydantic field errors into one readable sentence", () => {
    const body = {
      detail: [
        { loc: ["body", "target_amount"], msg: "Input should be greater than 0" },
        { loc: ["body"], msg: "Value error, net must equal gross minus deductions" },
      ],
    };
    expect(errorMessage(body, 422)).toBe(
      "Target amount: must be greater than 0. Net must equal gross minus deductions",
    );
  });

  it("tells the user how to start the server when it can't be reached", () => {
    expect(errorMessage(null, 0)).toMatch(/\.\/scripts\/dev/);
  });
});

describe("api requests", () => {
  it("raises ApiError with the server's message on a 4xx", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "duplicate account name" }), { status: 409 })),
    );
    await expect(api.accounts()).rejects.toEqual(new ApiError("Duplicate account name", 409));
  });

  it("sends filters as a query string and leaves out empty ones", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ items: [], total: 0 })));
    vi.stubGlobal("fetch", fetchMock);
    await api.transactions({ q: "", category: "Dining", needs_review: true });
    expect(fetchMock.mock.calls[0][0]).toBe("/api/transactions?category=Dining&needs_review=true");
  });
});
