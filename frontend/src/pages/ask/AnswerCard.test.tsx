import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { AgentResponse } from "../../lib/types";
import { AnswerCard, ProgressiveAnswerCard } from "./AnswerCard";

const base: AgentResponse = {
  question: "",
  status: "answered",
  answer: "",
  tool: null,
  data: null,
  sources: [],
  explanation_source: "llm",
  prompt_version: "router.v3",
  disclaimer: null,
};

describe("AnswerCard", () => {
  it("shows the tool, the reason, the Python figures and the prompt version for a finance answer", () => {
    render(
      <AnswerCard
        model="qwen2.5:3b"
        response={{
          ...base,
          answer: "You spent $60.00 in November.",
          tool: { name: "spending_summary", reason: "You asked about last month's spending.", arguments: {} },
          data: { income: "0.00", spending: "60.00" },
        }}
      />,
    );
    expect(screen.getByText("Picked: Spending summary")).toBeInTheDocument();
    expect(screen.getByText(/You asked about last month's spending/)).toBeInTheDocument();
    expect(screen.getByText("Calculated from your records")).toBeInTheDocument();
    expect(screen.getByText("$60.00")).toBeInTheDocument();
    expect(screen.getByText(/Written by qwen2.5:3b from the numbers above only/)).toBeInTheDocument();
    expect(screen.getByText("Technical detail: prompt router.v3")).toBeInTheDocument();
    // Plain-word tags still tell the language model's steps apart from the Python ones.
    expect(screen.getAllByText("AI model")).toHaveLength(2);
    expect(screen.getByText("Calculator")).toBeInTheDocument();
  });

  it("links every cited official source", () => {
    render(
      <AnswerCard
        response={{
          ...base,
          answer: "Your school issues a T2202 [1].",
          tool: { name: "search_tax_guidance", reason: "A tax-form question.", arguments: {} },
          data: { best_score: 0.77, threshold: 0.49 },
          sources: [
            { title: "Line 32300", url: "https://www.canada.ca/line-32300.html", heading: "Notes", snippet: "Contact your school", score: 0.77 },
          ],
        }}
      />,
    );
    const sources = screen.getByRole("list", { name: "Sources" });
    expect(within(sources).getByRole("link")).toHaveAttribute("href", "https://www.canada.ca/line-32300.html");
    expect(screen.getByText(/1 passage cited/)).toBeInTheDocument();
  });

  it("says plainly when no official source matched, and cites nothing", () => {
    render(
      <AnswerCard
        response={{
          ...base,
          status: "no_match",
          answer: "I couldn't find this in the official sources I have.",
          tool: { name: "search_tax_guidance", reason: "A tax question.", arguments: {} },
          data: { best_score: 0.31, threshold: 0.49 },
          explanation_source: "none",
        }}
      />,
    );
    expect(screen.getByText("No official source found")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Sources" })).not.toBeInTheDocument();
    expect(screen.getByText(/so it didn't guess/)).toBeInTheDocument();
  });

  it("handles malformed or non-http source URLs without crashing and omits calculation step for tool=none", () => {
    render(
      <AnswerCard
        sourceCount={12}
        response={{
          ...base,
          status: "answered",
          answer: "Check the official page.",
          tool: { name: "search_tax_guidance", reason: "Tax.", arguments: {} },
          explanation_source: "template",
          data: { best_score: 0.72, threshold: 0.49 },
          sources: [
            { title: "Bad link", url: "not-a-valid-url", heading: "Section", snippet: "Details", score: 0.72 },
            { title: "Unsafe link", url: "javascript:alert(1)", heading: "Section", snippet: "Details", score: 0.71 },
          ],
        }}
      />,
    );
    expect(screen.getByText("Searched 12 official CRA and Ontario pages")).toBeInTheDocument();
    expect(screen.getByText(/fallback summary from the retrieved source/)).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  });

  it("renders out-of-scope tool=none cleanly without showing a fake calculation step", () => {
    render(
      <AnswerCard
        response={{
          ...base,
          status: "no_match",
          answer: "I can only answer finance or tax questions.",
          tool: { name: "none", reason: "Poems are off-topic.", arguments: {} },
          explanation_source: "none",
        }}
      />,
    );
    expect(screen.getByText("Picked: No tool needed")).toBeInTheDocument();
    expect(screen.queryByText("Calculated from your records")).not.toBeInTheDocument();
  });

  it("offers clickable follow-up category chips when a category is unknown", async () => {
    const onFollowUp = vi.fn();
    render(
      <AnswerCard
        onFollowUp={onFollowUp}
        response={{
          ...base,
          answer: "TaxBuddy doesn't have a 'Dragons' category.",
          tool: { name: "spending_summary", reason: "Asked about dragons.", arguments: { category: "Dragons" } },
          explanation_source: "template",
          data: { unknown_category: "Dragons", available_categories: ["Groceries", "Dining"] },
        }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Check Groceries" }));
    expect(onFollowUp).toHaveBeenCalledWith("How much did I spend on Groceries?");
  });

  it("shows live Python figures in ProgressiveAnswerCard while the LLM is still writing", () => {
    render(
      <ProgressiveAnswerCard
        model="qwen2.5:3b"
        progress={{
          stage: "writing",
          tool: { name: "spending_summary", reason: "You asked about food.", arguments: { category: "Food" } },
          data: { spending: "128.77", income: "0.00" },
        }}
      />,
    );
    expect(screen.getByText("Picked: Spending summary")).toBeInTheDocument();
    expect(screen.getByText("$128.77")).toBeInTheDocument();
    expect(screen.getByText(/Summarizing with qwen2.5:3b/)).toBeInTheDocument();
  });
});
