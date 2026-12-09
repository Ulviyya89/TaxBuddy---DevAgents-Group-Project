import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "../components/AppShell";
import { Sheet } from "../components/Sheet";
import { ToastProvider } from "../components/Toast";
import { CategoryBars } from "../components/charts/CategoryBars";
import { TrendChart } from "../components/charts/TrendChart";
import { Card } from "../components/ui";
import { errorMessage } from "../lib/api";
import { ShellProvider } from "../lib/shell";
import type { Profile } from "../lib/types";
import { Onboarding } from "./Onboarding";
import { ASK_THREAD_KEY, Composer, TAX_THREAD_KEY, clearStoredConversations } from "./ask/AskBuddyPage";
import PaychequesPage from "./paycheques/PaychequesPage";
import SavingsPage from "./savings/SavingsPage";
import { ReceiptSheet } from "./transactions/ReceiptSheet";

function jsonResponse(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

describe("Frontend bug regressions", () => {
  it("keeps Composer draft intact when Enter is pressed while busy", async () => {
    const onAsk = vi.fn();
    render(<Composer busy={true} onAsk={onAsk} placeholder="Ask…" />);
    const input = screen.getByLabelText("Your question");
    await userEvent.type(input, "My draft{enter}");
    expect(onAsk).not.toHaveBeenCalled();
    expect(input).toHaveValue("My draft");
  });

  it("clears both stored chat threads on profile reset", () => {
    sessionStorage.setItem(ASK_THREAD_KEY, JSON.stringify([{ question: "q1" }]));
    sessionStorage.setItem(TAX_THREAD_KEY, JSON.stringify([{ question: "q2" }]));
    clearStoredConversations();
    expect(sessionStorage.getItem(ASK_THREAD_KEY)).toBeNull();
    expect(sessionStorage.getItem(TAX_THREAD_KEY)).toBeNull();
  });

  it("shows the friendly empty-state copy on SavingsPage when backend returns 404 no transactions", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.endsWith("/analytics/savings")) return jsonResponse({ detail: "no transactions in that period" }, 404);
        return jsonResponse([]);
      }),
    );
    render(
      <MemoryRouter>
        <ToastProvider>
          <SavingsPage />
        </ToastProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByText(/Import some transactions to get savings suggestions/)).toBeInTheDocument();
  });

  it("computes Paycheque net pay in exact cents without float drift (100.3 - 50.1 - 50.2 === 0)", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/paycheques/summary")) {
          return jsonResponse({ year: 2026, count: 0, gross: "0.00", net: "0.00", deductions: [], take_home_share: 0 });
        }
        return jsonResponse([]);
      }),
    );
    render(
      <MemoryRouter>
        <ToastProvider>
          <PaychequesPage />
        </ToastProvider>
      </MemoryRouter>,
    );
    await userEvent.click((await screen.findAllByRole("button", { name: /Add paycheque/ }))[0]);
    await userEvent.type(screen.getByLabelText("Gross pay"), "100.3");
    await userEvent.type(screen.getByLabelText("Income tax"), "50.1");
    await userEvent.type(screen.getByLabelText("CPP"), "50.2");

    expect(screen.getByText("$0.00")).toBeInTheDocument();
    expect(screen.queryByText("−$0.00")).not.toBeInTheDocument();
    const submitButtons = screen.getAllByRole("button", { name: "Add paycheque" });
    expect(submitButtons.at(-1)).toBeEnabled();
  });

  it("explains why Add paycheque is disabled when deductions exceed gross pay", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/paycheques/summary")) {
          return jsonResponse({ year: 2026, count: 0, gross: "0.00", net: "0.00", deductions: [], take_home_share: 0 });
        }
        return jsonResponse([]);
      }),
    );
    render(
      <MemoryRouter>
        <ToastProvider>
          <PaychequesPage />
        </ToastProvider>
      </MemoryRouter>,
    );
    await userEvent.click((await screen.findAllByRole("button", { name: /Add paycheque/ }))[0]);
    await userEvent.type(screen.getByLabelText("Gross pay"), "100");
    await userEvent.type(screen.getByLabelText("Income tax"), "150");

    const submit = screen.getAllByRole("button", { name: "Add paycheque" }).at(-1)!;
    expect(submit).toBeDisabled();
    expect(screen.getByText(/Deductions add up to more than gross pay/)).toBeInTheDocument();
  });

  it("clears a failed demo-data error when the welcome screen moves to account setup", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.endsWith("/demo/seed")) return jsonResponse({ detail: "Demo data could not be loaded." }, 500);
        if (url.includes("/transactions")) return jsonResponse({ items: [], total: 0 });
        return jsonResponse([]);
      }),
    );
    render(
      <MemoryRouter>
        <ShellProvider email="test@example.com" profile={{ id: 1, display_name: "", onboarded: false } as unknown as Profile} setProfile={() => {}}>
          <Onboarding />
        </ShellProvider>
      </MemoryRouter>,
    );
    await userEvent.click(screen.getByRole("button", { name: /Explore with demo data/ }));
    expect(await screen.findByText("Demo data could not be loaded.")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Set up my account" }));
    expect(screen.queryByText("Demo data could not be loaded.")).not.toBeInTheDocument();
  });

  it("assigns unique title ids across mounted Sheets and does not fire onClose twice", async () => {
    const onClose = vi.fn();
    const { container, rerender } = render(
      <>
        <Sheet open={true} onClose={onClose} title="First">A</Sheet>
        <Sheet open={true} onClose={() => {}} title="Second">B</Sheet>
      </>,
    );
    const dialogs = container.querySelectorAll("dialog");
    expect(dialogs[0].getAttribute("aria-labelledby")).not.toBe(dialogs[1].getAttribute("aria-labelledby"));

    await userEvent.click(screen.getAllByRole("button", { name: "Close" })[0]);
    expect(onClose).toHaveBeenCalledTimes(1);
    rerender(
      <>
        <Sheet open={false} onClose={onClose} title="First">A</Sheet>
        <Sheet open={true} onClose={() => {}} title="Second">B</Sheet>
      </>,
    );
    dialogs[0].dispatchEvent(new Event("close"));
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it("re-attaches TrendChart ResizeObserver when switching to Table and back to Chart", async () => {
    const observe = vi.fn();
    const disconnect = vi.fn();
    vi.stubGlobal("ResizeObserver", class { observe = observe; disconnect = disconnect; });
    render(<TrendChart data={[{ month: "2026-11", income: "1000.00", spending: "400.00", surplus: "600.00" }]} />);
    expect(observe).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByRole("radio", { name: "Table" }));
    expect(disconnect).toHaveBeenCalledTimes(1);

    await userEvent.click(screen.getByRole("radio", { name: "Chart" }));
    expect(observe).toHaveBeenCalledTimes(2);
  });

  it("omits Card default padding when flush is set", () => {
    const { container } = render(<Card flush>Content</Card>);
    expect(container.firstElementChild?.className).not.toContain("p-5");
  });

  it("closes AppShell mobile drawer on Escape and moves focus into the drawer", async () => {
    render(
      <MemoryRouter>
        <AppShell badges={{}} />
      </MemoryRouter>,
    );
    const openBtn = screen.getByRole("button", { name: "Open menu" });
    await userEvent.click(openBtn);
    const closeBtn = screen.getByRole("button", { name: "Close menu" });
    expect(closeBtn).toHaveFocus();
    await userEvent.keyboard("{Escape}");
    expect(screen.queryByRole("dialog", { name: "Menu" })).not.toBeInTheDocument();
  });

  it("renders Other deductions column in Paycheques table", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) => {
        if (url.includes("/paycheques/summary")) {
          return jsonResponse({ year: 2026, count: 1, gross: "1000.00", net: "760.00", deductions: [], take_home_share: 0.76 });
        }
        return jsonResponse([
          {
            id: 1,
            employer: "Demo Co",
            pay_date: "2026-11-15",
            gross: "1000.00",
            income_tax: "150.00",
            cpp: "50.00",
            ei: "15.00",
            other_deductions: "25.00",
            net: "760.00",
          },
        ]);
      }),
    );
    render(
      <MemoryRouter>
        <ToastProvider>
          <PaychequesPage />
        </ToastProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByRole("columnheader", { name: "Other" })).toBeInTheDocument();
    expect(screen.getByText("$25.00")).toBeInTheDocument();
  });

  it("humanizes Pydantic list validation errors without leaking raw 0-based array indices", () => {
    const msg = errorMessage(
      { detail: [{ loc: ["body", 0, "monthly_limit"], msg: "Input should be greater than 0" }] },
      422,
    );
    expect(msg).toBe("Monthly limit (row 1): must be greater than 0");
    expect(msg).not.toMatch(/^0 /);
  });

  it("makes CategoryBars clickable for real categories and keeps 'N more' non-clickable", async () => {
    const onSelect = vi.fn();
    render(
      <CategoryBars
        limit={1}
        onSelect={onSelect}
        data={[
          { category: "Housing", amount: "950.00", count: 1 },
          { category: "Dining", amount: "70.00", count: 2 },
        ]}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Housing/ }));
    expect(onSelect).toHaveBeenCalledWith("Housing");
    expect(screen.queryByRole("button", { name: /1 more/ })).not.toBeInTheDocument();
  });

  it("disables Choose photo in ReceiptSheet when no usable accounts exist or vision is off", () => {
    const { rerender } = render(
      <ReceiptSheet open={true} accounts={[]} categories={["Dining"]} onClose={() => {}} onSaved={() => {}} />,
    );
    expect(screen.getByRole("button", { name: /Choose photo/ })).toBeDisabled();
    expect(screen.getByText(/Add a chequing, savings or credit account/)).toBeInTheDocument();

    rerender(
      <ReceiptSheet
        open={true}
        accounts={[{ id: 1, name: "Chequing", kind: "chequing", institution: "", balance: "100.00", interest_rate: null, maturity_date: null }]}
        categories={["Dining"]}
        visionEnabled={false}
        onClose={() => {}}
        onSaved={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: /Choose photo/ })).toBeDisabled();
    expect(screen.getByText(/Receipt scanning isn't turned on/)).toBeInTheDocument();
  });
});
