// Overview: net worth, this month's income/spending/surplus, trend, categories, budgets,
// goals, alerts and upcoming payments. Every figure comes from the backend's calculations.

import { ArrowRight, Bell, CalendarClock, Check, Inbox, MessageCircle, Sparkles, ArrowDownLeft, ArrowUpRight, TrendingDown, TrendingUp, Wallet, PiggyBank, Lock, CreditCard } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { CategoryBars } from "../components/charts/CategoryBars";
import { TrendChart } from "../components/charts/TrendChart";
import { useToast } from "../components/Toast";
import type { Status } from "../components/ui";
import { Button, Card, EmptyState, ErrorState, LoadingCards, Meter, PageHeader, Select, StatTile, StatusPill } from "../components/ui";
import { api } from "../lib/api";
import { cad, daysUntil, greeting, monthLabel, percent, shortDate, toNumber } from "../lib/format";
import { useShell } from "../lib/shell";
import type { Alert, Budget, Dashboard as DashboardData } from "../lib/types";
import { useApi } from "../lib/useApi";

const KIND_LABEL: Record<string, string> = { chequing: "Chequing", savings: "Savings", gic: "GIC", credit: "Credit owed" };
const ALERTS_SHOWN = 3;

export function budgetStatus(budget: Pick<Budget, "share_used">): Status {
  if (budget.share_used >= 1) return "critical";
  if (budget.share_used >= 0.8) return "warning";
  return "good";
}

function delta(current: string, previous: string, upIsGood: boolean, partial: boolean) {
  const now = toNumber(current);
  const before = toNumber(previous);
  if (!before) return undefined;
  const change = now - before;
  const word = change >= 0 ? "more" : "less";
  const text = `${cad(Math.abs(change), { whole: true })} ${word} than last month${partial ? " so far" : ""}`;
  return { text, good: partial ? null : change === 0 ? null : (change > 0) === upIsGood };
}

/** The month's surplus or deficit (from the API) as one plain sentence, so nobody has to know the terms. */
export function surplusSentence(surplus: string, partial: boolean): string {
  const value = toNumber(surplus);
  const when = partial ? "so far this month" : "this month";
  if (value === 0) return `You spent exactly what you earned ${when}.`;
  const amount = cad(Math.abs(value));
  return value < 0 ? `You spent ${amount} more than you earned ${when}.` : `You earned ${amount} more than you spent ${when}.`;
}

const ALERT_STATUS: Record<Alert["severity"], Status> = { info: "info", warning: "warning", critical: "critical" };

export function monthBounds(month: string): { start: string; end: string } {
  const [y, m] = month.split("-").map(Number);
  const lastDay = new Date(y, m, 0).getDate();
  return { start: `${month}-01`, end: `${month}-${String(lastDay).padStart(2, "0")}` };
}

function transactionsHref(filters: Record<string, string | number | undefined>): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(filters)) {
    if (v !== undefined && v !== "") qs.set(k, String(v));
  }
  const query = qs.toString();
  return query ? `/transactions?${query}` : "/transactions";
}

function alertHref(alert: Alert, currentMonth: string): string {
  if (alert.kind === "gic_maturity") return "/accounts";
  if (alert.kind === "budget") {
    const category = alert.title.split(" is ")[0]?.trim();
    return category ? transactionsHref({ category, ...monthBounds(currentMonth) }) : "/savings#budgets";
  }
  const merchant = alert.title.replace(/\s+is due.*$/i, "").trim();
  return merchant ? transactionsHref({ q: merchant }) : "/transactions";
}

export function Dashboard() {
  const { profile, refreshBadges } = useShell();
  const toast = useToast();
  const navigate = useNavigate();
  const [month, setMonth] = useState<string>();
  const [showAll, setShowAll] = useState(false);
  const [dismissing, setDismissing] = useState<Set<number>>(() => new Set());
  const { data, error, loading, reload, setData } = useApi(() => api.dashboard(month), [month]);

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (loading && !data) return <LoadingCards count={4} />;
  if (!data) return null;
  const d: DashboardData = data;
  const partial = d.is_current_month;

  async function dismiss(alert: Alert) {
    if (dismissing.has(alert.id)) return;
    setDismissing((prev) => new Set(prev).add(alert.id));
    try {
      await api.markAlert(alert.id, true);
      const remaining = d.alerts.items.filter((a) => a.id !== alert.id);
      const nextUnread = Math.max(0, d.alerts.unread - 1);
      setData({ ...d, alerts: { unread: nextUnread, items: remaining } });
      refreshBadges();
      toast("Marked as read");
      if (remaining.length === 0 && nextUnread > 0) void reload();
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setDismissing((prev) => {
        const next = new Set(prev);
        next.delete(alert.id);
        return next;
      });
    }
  }

  return (
    <>
      <PageHeader
        title={greeting(profile.display_name)}
        subtitle={partial ? `Here's ${monthLabel(d.month)} so far.` : `Here's how ${monthLabel(d.month)} went.`}
        actions={
          <>
          <Link to="/ask" className="inline-flex h-10 items-center gap-2 rounded-xl bg-accent px-4 text-[14px] font-semibold text-white transition hover:brightness-110">
            <MessageCircle className="size-4" aria-hidden /> Ask Buddy
          </Link>
          {d.months_available.length > 1 && (
            <Select compact aria-label="Month" className="w-auto rounded-full" value={d.month} onChange={(e) => setMonth(e.target.value)}>
              {[...d.months_available].reverse().map((m) => (
                <option key={m} value={m}>
                  {monthLabel(m)}
                </option>
              ))}
            </Select>
          )}
          </>
        }
      />

      {d.review_count > 0 && (
        <Link
          to="/transactions?review=1"
          className="mb-5 flex items-center gap-3 rounded-[16px] bg-accent-soft px-4 py-3 text-[14px] text-accent-ink transition hover:brightness-95"
        >
          <Inbox className="size-5 shrink-0" aria-hidden />
          <span className="flex-1">
            <strong className="font-semibold">
              {d.review_count === 1 ? "1 transaction needs a quick look." : `${d.review_count} transactions need a quick look.`}
            </strong>{" "}
            {d.review_count === 1
              ? "TaxBuddy wasn't sure of its category, so it counts as Uncategorized until you confirm. Check it now."
              : "TaxBuddy wasn't sure of their categories, so they count as Uncategorized until you confirm. Check them now."}
          </span>
          <ArrowRight className="size-4 shrink-0" aria-hidden />
        </Link>
      )}

      <div className="grid min-w-0 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <div className="relative overflow-hidden rounded-[20px] bg-[#79543D] p-6 text-white">
          <div aria-hidden className="pointer-events-none absolute -right-12 -top-20 size-64 rounded-full border-[35px] border-white/5" />
          <div aria-hidden className="pointer-events-none absolute -bottom-24 right-20 size-48 rounded-full bg-white/5" />
          <p className="relative text-[14px] font-medium text-[#F1E8DC]">Total net worth</p>
          <p className="hero-figure relative mt-3">{cad(d.balances.net_worth)}</p>
          <p className="relative mt-3 text-[14px] text-[#F1E8DC]">What you have in your accounts, minus what you owe.</p></div>
          <div className="flex flex-wrap gap-2 empty:hidden">
            {!d.balances.accounts.length && (
              <Link to="/accounts" className="text-[14px] font-medium text-accent-ink">
                Add your accounts →
              </Link>
            )}
          </div>
          <div className="dashboard-metrics mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="metric-income"><ArrowDownLeft className="mb-3 size-6 text-accent-ink" aria-hidden /><StatTile label="Income" value={cad(d.summary.income)} delta={delta(d.summary.income, d.previous.income, true, partial)} /></div>
            <div className="metric-spending"><ArrowUpRight className="mb-3 size-6 text-accent-ink" aria-hidden /><StatTile
              label="Spending"
              value={cad(d.summary.spending)}
              delta={delta(d.summary.spending, d.previous.spending, false, partial)}
            /></div>
            <div className={toNumber(d.summary.surplus) < 0 ? "metric-deficit" : "metric-surplus"}>
              {toNumber(d.summary.surplus) < 0
                ? <TrendingDown className="mb-3 size-6 text-critical-ink" aria-hidden />
                : <TrendingUp className="mb-3 size-6 text-good-ink" aria-hidden />}
              <StatTile
              label={toNumber(d.summary.surplus) < 0 ? "Deficit" : "Surplus"}
              value={cad(Math.abs(toNumber(d.summary.surplus)))}
              hint={d.summary.transfers_excluded ? `${d.summary.transfers_excluded} transfers between your accounts left out` : undefined}
            /></div>
          </div>
          <p className="mt-3 rounded-xl bg-surface-2 px-4 py-3 text-[13px] font-medium">{surplusSentence(d.summary.surplus, partial)}</p>
          {d.balances.accounts.length > 0 && (
            <ul className="mt-4 grid gap-2 sm:grid-cols-2">
              {d.balances.accounts.map((a) => (
                <li key={a.id}>
                  <Link
                    to={a.kind === "gic" ? "/accounts" : transactionsHref({ account: a.id })}
                    className="flex items-center justify-between gap-3 rounded-[12px] bg-surface-2 px-3.5 py-2.5 transition hover:bg-surface-3"
                  >
                    <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent-soft text-accent-ink">
                      {a.kind === "savings" ? <PiggyBank className="size-5" aria-hidden />
                        : a.kind === "gic" ? <Lock className="size-5" aria-hidden />
                        : a.kind === "credit" ? <CreditCard className="size-5" aria-hidden />
                        : <Wallet className="size-5" aria-hidden />}
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[14px] font-medium">{a.name}</span>
                      <span className="block text-[13px] text-ink-3">
                        {[a.name.toLowerCase().includes(a.kind) ? null : KIND_LABEL[a.kind], a.maturity_date && `matures ${shortDate(a.maturity_date)}`].filter(Boolean).join(" · ")}
                      </span>
                    </span>
                    <span className="tabular shrink-0 whitespace-nowrap text-[14px] font-semibold">{cad(a.balance)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card
          title={
            <span className="flex items-center gap-2">
              <Bell className="size-5 text-accent-ink" aria-hidden /> Alerts {d.alerts.unread > 0 && <span className="rounded-full bg-critical-ink px-1.5 text-[12px] leading-5 text-surface">{d.alerts.unread}</span>}
            </span>
          }
          subtitle="Bills, budgets and upcoming dates"
        >
          {d.alerts.items.length > 0 && (
            <ul className="flex flex-col divide-y divide-hairline">
              {d.alerts.items.slice(0, showAll ? undefined : ALERTS_SHOWN).map((alert) => {
                const thisMonth = new Date().toLocaleDateString("en-CA").slice(0, 7);
                return (
                  <li key={alert.id} className="flex items-start gap-2 py-3 first:pt-0 last:pb-0">
                    <Link
                      to={alertHref(alert, thisMonth)}
                      className="group -m-1.5 min-w-0 flex-1 rounded-[10px] p-1.5 transition hover:bg-surface-2"
                    >
                      <div className="mb-1">
                        <StatusPill status={ALERT_STATUS[alert.severity]} />
                      </div>
                      <p className="text-[14px] font-semibold group-hover:text-accent-ink">{alert.title}</p>
                      <p className="text-[13px] text-ink-2">{alert.message}</p>
                    </Link>
                    <button
                      onClick={() => dismiss(alert)}
                      disabled={dismissing.has(alert.id)}
                      aria-label={`Mark as read: ${alert.title}`}
                      title="Mark as read"
                      className="grid size-8 shrink-0 place-items-center rounded-full text-ink-3 hover:bg-surface-2 hover:text-ink disabled:opacity-40"
                    >
                      <Check className="size-4" aria-hidden />
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
          {d.alerts.items.length > ALERTS_SHOWN && (
            <Button variant="plain" size="sm" className="mt-2 -ml-3" onClick={() => setShowAll(!showAll)}>
              {showAll ? "Show fewer" : `Show all ${d.alerts.items.length}`}
            </Button>
          )}
          {d.alerts.unread > d.alerts.items.length && (
            <p className="mt-2 text-[12px] text-ink-3">Showing latest {d.alerts.items.length} of {d.alerts.unread} unread alerts.</p>
          )}
          {d.alerts.items.length === 0 && (
            <EmptyState icon={<Bell className="size-6" />} title="All clear" message="No budget, subscription or GIC alerts right now." />
          )}
        </Card>

        <Card className="xl:col-span-2" title="Income and spending" subtitle="Transfers between your own accounts are left out">
          {d.trend.length ? (
            <TrendChart data={d.trend} />
          ) : (
            <EmptyState icon={<Sparkles className="size-6" />} title="No history yet" message="Import a bank CSV to see your months side by side."
              action={<Button onClick={() => navigate("/transactions?import=1")}>Import transactions</Button>} />
          )}
        </Card>

        <Card title="Spending breakdown" subtitle={monthLabel(d.month)}>
          {d.summary.spending_by_category.length ? (
            <CategoryBars
              data={d.summary.spending_by_category}
              onSelect={(category) => navigate(transactionsHref({ category, ...monthBounds(d.month) }))}
            />
          ) : (
            <p className="text-[14px] text-ink-2">No spending recorded for this month.</p>
          )}
        </Card>

        <Card title="Budgets" subtitle="This month" action={<Link className="text-[14px] font-medium text-accent-ink" to="/savings#budgets">Edit</Link>}>
          {d.budgets.length ? (
            <ul className="flex flex-col gap-2">
              {d.budgets.map((b) => {
                const status = budgetStatus(b);
                const thisMonth = new Date().toLocaleDateString("en-CA").slice(0, 7);
                return (
                  <li key={b.category}>
                    <Link
                      to={transactionsHref({ category: b.category, ...monthBounds(thisMonth) })}
                      className="group -mx-2 block rounded-[12px] px-2 py-1.5 transition hover:bg-surface-2"
                    >
                      <div className="mb-1.5 flex items-baseline justify-between gap-2 text-[14px]">
                        <span className="font-medium group-hover:text-accent-ink">{b.category}</span>
                        <span className="tabular whitespace-nowrap text-ink-2">
                          {cad(b.spent_this_month, { whole: true })} of {cad(b.monthly_limit, { whole: true })}
                        </span>
                      </div>
                      <Meter share={b.share_used} status={status} label={`${b.category}: ${percent(b.share_used)} of budget`} />
                      {status !== "good" && (
                        <div className="mt-1.5">
                          <StatusPill status={status}>{status === "critical" ? "Over budget" : `${percent(b.share_used)} used`}</StatusPill>
                        </div>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-[14px] text-ink-2">Set monthly limits in Savings & goals to get budget alerts.</p>
          )}
        </Card>

        <Card title="Savings goals" action={<Link className="text-[14px] font-medium text-accent-ink" to="/savings">All goals</Link>}>
          {d.goals.length ? (
            <ul className="flex flex-col gap-4">
              {d.goals.map((g) => (
                <li key={g.id}>
                  <div className="mb-1.5 flex items-baseline justify-between gap-2 text-[14px]">
                    <span className="font-medium">{g.name}</span>
                    <span className="tabular text-ink-2">{percent(g.progress)}</span>
                  </div>
                  <Meter share={g.progress} status="info" label={`${g.name}: ${percent(g.progress)} saved`} />
                  <p className="mt-1.5 text-[13px] text-ink-3">
                    {cad(g.saved_amount, { whole: true })} of {cad(g.target_amount, { whole: true })}
                    {g.monthly_needed && ` · ${cad(g.monthly_needed, { whole: true })}/month to finish on time`}
                  </p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-[14px] text-ink-2">No goals yet.</p>
          )}
        </Card>

        <Card title="Upcoming payments" subtitle="Recurring payments found in your history">
          {d.recurring.length ? (
            <ul className="flex flex-col divide-y divide-hairline">
              {d.recurring.map((r) => {
                const days = daysUntil(r.next_expected_date);
                const cleanName = r.merchant.replace(/\s\S*\d\S*/g, "").trim();
                return (
                  <li key={r.merchant} className="py-1 first:pt-0 last:pb-0">
                    <Link
                      to={transactionsHref({ q: cleanName })}
                      className="group -mx-2 flex items-center gap-3 rounded-[12px] px-2 py-1.5 transition hover:bg-surface-2"
                    >
                      <span className="grid size-9 shrink-0 place-items-center rounded-[10px] bg-surface-2 text-ink-2">
                        <CalendarClock className="size-4" aria-hidden />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[14px] font-medium group-hover:text-accent-ink">{cleanName}</p>
                        <p className="text-[13px] text-ink-3">
                          {r.cadence} · {days < 0 ? `was due ${shortDate(r.next_expected_date)}` : days === 0 ? "due today" : `in ${days} day${days === 1 ? "" : "s"}`}
                        </p>
                      </div>
                      <span className="tabular shrink-0 whitespace-nowrap text-[14px] font-medium">{cad(r.typical_amount)}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="text-[14px] text-ink-2">Nothing recurring found yet; it takes three similar payments.</p>
          )}
        </Card>
      </div>

      <Link
        to="/ask"
        className="mt-5 flex items-center gap-4 rounded-[var(--radius-card)] bg-surface p-5 shadow-card transition hover:shadow-lift"
      >
        <span className="grid size-11 place-items-center rounded-[13px] bg-accent text-white">
          <MessageCircle className="size-5" aria-hidden />
        </span>
        <span className="flex-1">
          <span className="block text-[16px] font-semibold">Ask Buddy</span>
          <span className="block text-[14px] text-ink-2">“How much could I save?” · “What did I spend on dining last month?”</span>
        </span>
        <ArrowRight className="size-5 text-ink-3" aria-hidden />
      </Link>
    </>
  );
}
