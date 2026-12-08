import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Prediction, Transaction } from "../../lib/types";
import { TransactionSheet } from "./TransactionSheet";

const bakery: Transaction = {
  id: 7,
  date: "2026-12-03",
  description: "SQ *KENSINGTON BAKERY",
  amount: "-12.75",
  category: "Groceries",
  category_source: "model",
  confidence: 0.27,
  needs_review: true,
  account_id: 1,
  account_name: "Chequing",
};

const prediction: Prediction = {
  category: "Groceries",
  confidence: 0.27,
  needs_review: true,
  threshold: 0.36,
  top_words: [{ word: "bakery", weight: 1.2 }],
  alternatives: [{ category: "Dining", confidence: 0.22 }],
};

function respond(body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } }));
}

afterEach(() => vi.unstubAllGlobals());

describe("TransactionSheet", () => {
  it("explains an uncertain suggestion and saves the category the user picks", async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) =>
      url.endsWith("/ml/predict")
        ? respond(prediction)
        : respond({ ...bakery, ...JSON.parse(String(init?.body)), category_source: "user", needs_review: false }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const onSaved = vi.fn();

    render(<TransactionSheet transaction={bakery} categories={["Groceries", "Dining"]} onClose={() => {}} onSaved={onSaved} onDeleted={() => {}} />);

    expect(await screen.findByText(/at least 36% sure/)).toBeInTheDocument();
    expect(screen.getByText("bakery")).toBeInTheDocument();
    expect(screen.getByText(/Dining \(22%\)/)).toBeInTheDocument();

    expect(screen.getByText("Is this Groceries? If not, choose the right category.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Yes, it's Groceries" })).toBeEnabled();

    await userEvent.click(screen.getByRole("button", { name: "Dining" }));
    await userEvent.click(screen.getByRole("button", { name: "Save category" }));

    const [url, init] = fetchMock.mock.calls.at(-1)!;
    expect(url).toBe("/api/transactions/7");
    expect(init).toMatchObject({ method: "PATCH", body: JSON.stringify({ category: "Dining" }) });
    expect(onSaved).toHaveBeenCalledWith(expect.objectContaining({ category: "Dining", needs_review: false }));
  });

  it("requires confirmation before deleting and resets state for the next transaction", async () => {
    const second: Transaction = { ...bakery, id: 8, description: "DEMO CAFE" };
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string, init?: RequestInit) =>
        init?.method === "DELETE"
          ? Promise.resolve(new Response(null, { status: 204 }))
          : url.endsWith("/ml/predict")
            ? respond(prediction)
            : respond(bakery),
      ),
    );
    const onDeleted = vi.fn();
    const { rerender } = render(
      <TransactionSheet transaction={bakery} categories={["Groceries", "Dining"]} onClose={() => {}} onSaved={() => {}} onDeleted={onDeleted} />,
    );

    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(onDeleted).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Confirm delete" }));
    expect(onDeleted).toHaveBeenCalledWith(7);

    // Close and reopen with another transaction: Delete must be back to initial enabled state.
    rerender(<TransactionSheet transaction={null} categories={["Groceries", "Dining"]} onClose={() => {}} onSaved={() => {}} onDeleted={onDeleted} />);
    rerender(<TransactionSheet transaction={second} categories={["Groceries", "Dining"]} onClose={() => {}} onSaved={() => {}} onDeleted={onDeleted} />);
    expect(await screen.findByText(/at least 36% sure/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete" })).toBeEnabled();
  });

  it("shows a readable fallback instead of an infinite skeleton when /ml/predict fails", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(new Response(JSON.stringify({ detail: "untrained" }), { status: 503 }))));
    render(<TransactionSheet transaction={bakery} categories={["Groceries"]} onClose={() => {}} onSaved={() => {}} onDeleted={() => {}} />);
    expect(await screen.findByText(/Model explanation isn't available/)).toBeInTheDocument();
  });
});
