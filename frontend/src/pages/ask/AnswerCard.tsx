// An AI answer that shows its work: which tool the agent chose and why (LLM), what Python
// calculated or which official passages it found (tools), and who wrote the explanation.
// Step tags use plain words ("AI model", "Calculator", "Search") so anyone can tell the
// language model's steps from the Python ones.

import { BookOpenCheck, Calculator, ExternalLink, Loader2, MessageSquareText, Route, SearchX, ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";

import { StatusPill, cx } from "../../components/ui";
import { cad } from "../../lib/format";
import type { AgentResponse, SourceRef } from "../../lib/types";

export interface TurnProgress {
  stage: "routing" | "calculating" | "writing";
  tool?: NonNullable<AgentResponse["tool"]>;
  prompt_version?: string;
  data?: Record<string, unknown> | null;
  sources?: SourceRef[];
  no_match?: boolean;
}

export const TOOL_NAMES: Record<string, string> = {
  spending_summary: "Spending summary",
  recurring_payments: "Recurring payments",
  savings_suggestions: "Savings suggestions",
  search_tax_guidance: "Official tax guidance search",
};

const FIGURE_LABELS: Record<string, string> = {
  income: "Income",
  spending: "Spending",
  surplus: "Left over",
  potential_monthly_savings: "Could save / month",
  average_monthly_surplus: "Left over / month (average)",
  total_monthly_cost: "Total / month",
  subscriptions_monthly_cost: "Subscriptions / month",
  all_regular_payments_monthly_cost: "All regular payments / month",
};

function Step({ icon, title, tag, children }: { icon: ReactNode; title: string; tag: string; children: ReactNode }) {
  return (
    <li className="relative flex gap-3 pb-4 last:pb-0">
      <span className="absolute top-8 bottom-0 left-[13px] w-px bg-hairline-strong [li:last-child>&]:hidden" aria-hidden />
      <span className="grid size-7 shrink-0 place-items-center rounded-full bg-surface text-accent-ink shadow-card [&>svg]:size-3.5">{icon}</span>
      <div className="min-w-0 flex-1 pt-0.5">
        <p className="flex flex-wrap items-center gap-2 text-[13px] font-semibold">
          {title}
          <span className="rounded-full bg-surface px-1.5 py-px text-[12px] font-semibold tracking-wide text-ink-3 uppercase">{tag}</span>
        </p>
        <div className="mt-1 text-[13px] text-ink-2">{children}</div>
      </div>
    </li>
  );
}

function Figures({ data }: { data: Record<string, unknown> }) {
  const figures = Object.entries(FIGURE_LABELS).filter(([key]) => typeof data[key] === "string");
  const payments = Array.isArray(data.payments) ? (data.payments as { merchant: string; monthly_cost: string }[]) : [];
  const categories = Array.isArray(data.spending_by_category)
    ? (data.spending_by_category as { category: string; amount: string }[]).slice(0, 4)
    : [];
  const available = Array.isArray(data.available_categories) ? (data.available_categories as string[]) : [];
  const period = data.start && data.end ? `${data.start} to ${data.end}` : null;
  if (typeof data.unknown_category === "string") {
    return (
      <div className="flex flex-col gap-2">
        <span>No “{data.unknown_category}” category in TaxBuddy.</span>
        {available.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {available.map((cat) => (
              <span key={cat} className="rounded-[8px] bg-surface px-2 py-1 text-ink">
                {cat}
              </span>
            ))}
          </div>
        )}
      </div>
    );
  }
  if (!figures.length && !payments.length) return <span>No records matched.</span>;
  return (
    <div className="flex flex-col gap-2">
      {period && <span>Period: {period}</span>}
      <div className="flex flex-wrap gap-1.5">
        {figures.map(([key, label]) => (
          <span key={key} className="rounded-[8px] bg-surface px-2 py-1 text-ink">
            <span className="text-ink-3">{label}</span> <span className="tabular font-semibold">{cad(data[key] as string)}</span>
          </span>
        ))}
        {categories.map((c) => (
          <span key={c.category} className="rounded-[8px] bg-surface px-2 py-1 text-ink">
            <span className="text-ink-3">{c.category}</span> <span className="tabular font-semibold">{cad(c.amount)}</span>
          </span>
        ))}
        {payments.slice(0, 5).map((p) => (
          <span key={p.merchant} className="rounded-[8px] bg-surface px-2 py-1 text-ink">
            <span className="text-ink-3">{p.merchant}</span> <span className="tabular font-semibold">{cad(p.monthly_cost)}/mo</span>
          </span>
        ))}
      </div>
    </div>
  );
}

export function safeHttpUrl(raw: string): URL | null {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed : null;
  } catch {
    return null;
  }
}

export function SourceCard({ source, index }: { source: SourceRef; index: number }) {
  const parsed = safeHttpUrl(source.url);
  const content = (
    <>
      <span className="flex items-start gap-2">
        <span className="grid size-5 shrink-0 place-items-center rounded-full bg-accent-soft text-[12px] font-semibold text-accent-ink">{index}</span>
        <span className="min-w-0 flex-1">
          <span className="line-clamp-2 text-[13px] font-semibold group-hover:text-accent-ink">{source.title}</span>
          <span className="block truncate text-[13px] text-ink-3">{source.heading}</span>
        </span>
        {parsed && <ExternalLink className="size-3.5 shrink-0 text-ink-3" aria-hidden />}
      </span>
      <span className="mt-2 line-clamp-3 text-[13px] text-ink-2">{source.snippet}</span>
      <span className="mt-2 text-[12px] text-ink-3">
        {parsed ? `${parsed.hostname} · ` : ""}closeness {source.score.toFixed(2)}
      </span>
    </>
  );
  return (
    <li>
      {parsed ? (
        <a
          href={parsed.toString()}
          target="_blank"
          rel="noreferrer"
          className="group flex h-full flex-col rounded-[14px] border border-hairline bg-surface p-3.5 transition hover:border-accent hover:shadow-card"
        >
          {content}
        </a>
      ) : (
        <div className="flex h-full flex-col rounded-[14px] border border-hairline bg-surface p-3.5">{content}</div>
      )}
    </li>
  );
}

export function ProgressiveAnswerCard({
  progress,
  model,
  sourceCount,
}: {
  progress: TurnProgress;
  model?: string;
  sourceCount?: number;
}) {
  const isNone = progress.tool?.name === "none";
  const tool = progress.tool ? (isNone ? "No tool needed" : (TOOL_NAMES[progress.tool.name] ?? progress.tool.name)) : null;
  const isTax = progress.tool?.name === "search_tax_guidance";
  const best = typeof progress.data?.best_score === "number" ? (progress.data.best_score as number) : null;
  const threshold = typeof progress.data?.threshold === "number" ? (progress.data.threshold as number) : null;
  const sources = progress.sources ?? [];
  const headline =
    progress.stage === "routing"
      ? "Understanding your question…"
      : progress.stage === "calculating"
        ? isTax
          ? "Searching official CRA and Ontario pages…"
          : "Calculating from your records…"
        : isTax
          ? "Preparing your tax guidance…"
          : "Preparing your financial summary…";

  return (
    <article role="status" className="enter rounded-[20px] bg-surface p-5 shadow-card" aria-label="Working on answer">
      <div className="flex items-center gap-2.5 text-[15px] text-ink-2">
        <Loader2 className="size-4 shrink-0 animate-spin text-accent" aria-hidden />
        <span>{headline}</span>
      </div>

      {sources.length > 0 && (
        <details open className="group/sources mt-4 min-w-0 rounded-xl border border-hairline p-3">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-[13px] font-semibold text-ink-2">
            <span>Official sources</span>
            <span className="font-normal text-ink-3 group-open/sources:hidden">Show</span>
            <span className="hidden font-normal text-ink-3 group-open/sources:inline">Hide</span>
          </summary>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2" aria-label="Sources">
            {sources.map((s, i) => (
              <SourceCard key={`${s.url}-${s.heading}-${i}`} source={s} index={i + 1} />
            ))}
          </ul>
        </details>
      )}

      {progress.tool && (
        <details open className="group mt-4 rounded-[16px] bg-surface-2 p-4">
          <summary className="cursor-pointer text-[13px] font-semibold text-ink-2">How I'm getting this</summary>
          <ol className="mt-3">
            <Step icon={<Route />} title={`Picked: ${tool}`} tag="AI model">
              “{progress.tool.reason}”
            </Step>
            {progress.stage === "writing" && !isNone && (
              isTax ? (
                <Step
                  icon={progress.no_match ? <SearchX /> : <BookOpenCheck />}
                  title={sourceCount ? `Searched ${sourceCount} official CRA and Ontario pages` : "Searched official CRA and Ontario pages"}
                  tag="Search"
                >
                  {best !== null && threshold !== null && (
                    <>
                      The closest page scored {best.toFixed(2)}; TaxBuddy only answers from {threshold.toFixed(2)} or higher.{" "}
                      {progress.no_match ? "Nothing was close enough, so it won't guess." : `${sources.length} passage${sources.length === 1 ? "" : "s"} found.`}
                    </>
                  )}
                </Step>
              ) : (
                <Step icon={<Calculator />} title="Calculated from your records" tag="Calculator">
                  {progress.data ? <Figures data={progress.data} /> : "No calculation needed."}
                </Step>
              )
            )}
            {progress.stage === "writing" && !isNone && !progress.no_match && (
              <Step icon={<Loader2 className="animate-spin" />} title="Writing the answer" tag="AI model">
                Summarizing with {model ?? "the language model"} from {isTax ? "the passages above" : "the numbers above"} only…
              </Step>
            )}
          </ol>
        </details>
      )}
    </article>
  );
}

export function AnswerCard({
  response,
  model,
  sourceCount,
  onFollowUp,
}: {
  response: AgentResponse;
  model?: string;
  sourceCount?: number;
  onFollowUp?: (question: string) => void;
}) {
  const r = response;
  const isNone = r.tool?.name === "none";
  const tool = r.tool ? (isNone ? "No tool needed" : (TOOL_NAMES[r.tool.name] ?? r.tool.name)) : null;
  const isTax = r.tool?.name === "search_tax_guidance";
  const best = typeof r.data?.best_score === "number" ? (r.data.best_score as number) : null;
  const threshold = typeof r.data?.threshold === "number" ? (r.data.threshold as number) : null;
  const followUpCategories =
    typeof r.data?.unknown_category === "string" && Array.isArray(r.data.available_categories)
      ? (r.data.available_categories as string[]).slice(0, 6)
      : [];

  return (
    <article className="rounded-[20px] bg-surface p-5 shadow-card" aria-label="Answer">
      <div className="mb-4 flex items-center gap-2.5">
        <span className="grid size-9 place-items-center rounded-xl bg-accent-soft text-accent-ink">
          <MessageSquareText className="size-5" aria-hidden />
        </span>
        <span className="text-[14px] font-semibold">Buddy</span>
      </div>
      {r.status !== "answered" && (
        <div className="mb-2">
          {r.status === "no_match" ? (
            <StatusPill status="info">{isTax ? "No official source found" : "Outside what I can answer"}</StatusPill>
          ) : (
            <StatusPill status="critical">Something went wrong</StatusPill>
          )}
        </div>
      )}
      <p className={cx("text-[16px] leading-relaxed whitespace-pre-line break-words", r.status === "error" && "text-critical-ink")}>{r.answer}</p>

      {onFollowUp && followUpCategories.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2" aria-label="Suggested categories">
          {followUpCategories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => onFollowUp(`How much did I spend on ${cat}?`)}
              className="rounded-full bg-accent-soft px-3 py-1.5 text-[13px] font-medium text-accent-ink transition hover:brightness-95"
            >
              Check {cat}
            </button>
          ))}
        </div>
      )}

      {r.sources.length > 0 && (
        <details open className="group/sources mt-4 min-w-0 rounded-xl border border-hairline p-3">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-3 text-[13px] font-semibold text-ink-2">
            <span>Official sources</span>
            <span className="font-normal text-ink-3 group-open/sources:hidden">Show</span>
            <span className="hidden font-normal text-ink-3 group-open/sources:inline">Hide</span>
          </summary>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2" aria-label="Sources">
            {r.sources.map((s, i) => (
              <SourceCard key={`${s.url}-${s.heading}-${i}`} source={s} index={i + 1} />
            ))}
          </ul>
        </details>
      )}

      {r.tool && (
        <details open className="group mt-4 rounded-[16px] bg-surface-2 p-4">
          <summary className="flex cursor-pointer list-none items-center justify-between text-[13px] font-semibold text-ink-2">
            How I got this
            <span className="text-[13px] font-normal text-ink-3">
              <span className="group-open:hidden">Show</span>
              <span className="hidden group-open:inline">Hide</span>
            </span>
          </summary>
          <ol className="mt-3">
            <Step icon={<Route />} title={`Picked: ${tool}`} tag="AI model">
              “{r.tool.reason}”
            </Step>
            {isTax ? (
              <Step
                icon={r.status === "no_match" ? <SearchX /> : <BookOpenCheck />}
                title={sourceCount ? `Searched ${sourceCount} official CRA and Ontario pages` : "Searched official CRA and Ontario pages"}
                tag="Search"
              >
                {best !== null && threshold !== null && (
                  <>
                    The closest page scored {best.toFixed(2)}; TaxBuddy only answers from {threshold.toFixed(2)} or higher.{" "}
                    {r.status === "no_match" ? "Nothing was close enough, so it didn't guess." : `${r.sources.length} passage${r.sources.length === 1 ? "" : "s"} cited.`}
                  </>
                )}
              </Step>
            ) : (
              !isNone && (
                <Step icon={<Calculator />} title="Calculated from your records" tag="Calculator">
                  {r.data ? <Figures data={r.data} /> : "No calculation needed."}
                </Step>
              )
            )}
            <Step icon={<MessageSquareText />} title="Wrote the answer" tag={r.explanation_source === "llm" ? "AI model" : "Fixed text"}>
              {r.explanation_source === "llm"
                ? `Written by ${model ?? "the language model"} from ${isTax ? "the cited passages" : "the numbers above"} only.`
                : r.explanation_source === "template"
                  ? isTax
                    ? "TaxBuddy used its own fallback summary from the retrieved source."
                    : "The model's wording didn't match the calculated numbers, so TaxBuddy used its own fixed summary instead."
                  : "No explanation was generated."}
            </Step>
          </ol>
          <p className="mt-3 text-[12px] text-ink-3">Technical detail: prompt {r.prompt_version}</p>
        </details>
      )}

      {r.disclaimer && (
        <p className="mt-3 flex items-start gap-1.5 text-[13px] text-ink-3">
          <ShieldAlert className="mt-px size-3.5 shrink-0" aria-hidden />
          {r.disclaimer}
        </p>
      )}
      {best !== null && r.status === "answered" && threshold !== null && best - threshold < 0.05 && (
        <p className="mt-2 text-[13px] text-warning-ink">
          This match is close to the cut-off (closeness {best.toFixed(2)}), so check the source before relying on it.
        </p>
      )}
    </article>
  );
}
