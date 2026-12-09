import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Account, ReceiptDraft } from "../../lib/types";
import { ReceiptSheet } from "./ReceiptSheet";

const chequing: Account = {
  id: 1,
  name: "Chequing",
  kind: "chequing",
  institution: "Demo Bank",
  balance: "100.00",
  interest_rate: null,
  maturity_date: null,
};

const unsure: ReceiptDraft = {
  date: "2026-12-05",
  description: "Kensington Bakery",
  amount: "-12.75",
  category: "Groceries",
  confidence: 0.27,
  needs_review: true,
  model: "muse-ember-1.0",
};

function respond(body: unknown, status = 200) {
  return Promise.resolve(
    new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe("ReceiptSheet", () => {
  it("fills a draft from the photo, makes the user choose an unsure category, then saves spending", async () => {
    const fetchMock = vi.fn((url: string, init?: RequestInit) =>
      url.endsWith("/transactions/receipt")
        ? respond(unsure)
        : respond({ id: 9, account_id: 1, account_name: "Chequing", category_source: "user", needs_review: false, confidence: null, ...JSON.parse(String(init?.body)) }, 201),
    );
    vi.stubGlobal("fetch", fetchMock);
    const onSaved = vi.fn();
    render(<ReceiptSheet open accounts={[chequing]} categories={["Groceries", "Dining"]} onClose={() => {}} onSaved={onSaved} />);

    await userEvent.upload(screen.getByLabelText("Receipt photo"), new File(["fake"], "receipt.jpg", { type: "image/jpeg" }));

    expect(await screen.findByDisplayValue("Kensington Bakery")).toBeInTheDocument();
    expect(screen.getByDisplayValue("12.75")).toBeInTheDocument();
    expect(screen.getByText(/Suggested: Groceries \(27% sure\)\. Please confirm or correct\./)).toBeInTheDocument();
    const save = screen.getByRole("button", { name: "Save transaction" });
    expect(save).toBeDisabled();

    await userEvent.selectOptions(screen.getByLabelText("Category"), "Groceries");
    await userEvent.click(save);

    const [url, init] = fetchMock.mock.calls.at(-1)!;
    expect(url).toBe("/api/transactions");
    expect(JSON.parse(String(init?.body))).toEqual({
      account_id: 1,
      date: "2026-12-05",
      description: "Kensington Bakery",
      amount: "-12.75",
      category: "Groceries",
    });
    expect(onSaved).toHaveBeenCalledWith(expect.objectContaining({ id: 9, category: "Groceries" }));
  });

  it("shows the API's message when scanning is off", async () => {
    vi.stubGlobal("fetch", vi.fn(() => respond({ detail: "receipt scanning is off; set VISION_MODEL" }, 503)));
    render(<ReceiptSheet open accounts={[chequing]} categories={[]} onClose={() => {}} onSaved={() => {}} />);

    await userEvent.upload(screen.getByLabelText("Receipt photo"), new File(["fake"], "r.png", { type: "image/png" }));

    expect(await screen.findByText(/set VISION_MODEL/)).toBeInTheDocument();
  });
});
