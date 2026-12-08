// Savings: the engine's suggestions, savings goals, and the monthly budgets that drive alerts.

import { AlertTriangle, Plus, Repeat, Scissors, Target, Trash2, TrendingUp, X } from "lucide-react";
import type { FormEvent, ReactNode } from "react";
import { useEffect, useRef, useState } from "react";

import { Sheet } from "../../components/Sheet";
import { useToast } from "../../components/Toast";
import { Button, Card, EmptyState, ErrorState, Field, InlineError, Meter, PageHeader, Select, Skeleton, StatTile, TextInput } from "../../components/ui";
import { api } from "../../lib/api";
import { cad, longDate, monthLabel, percent } from "../../lib/format";
import { useOptionalShell } from "../../lib/shell";
import type { Goal, SavingsSuggestion } from "../../lib/types";
import { useApi } from "../../lib/useApi";
import { budgetStatus } from "../Dashboard";

const SUGGESTION_ICON: Record<SavingsSuggestion["kind"], ReactNode> = {
  reduce_category: <Scissors className="size-4" />,
  review_subscription: <Repeat className="size-4" />,
  save_surplus: <TrendingUp className="size-4" />,
  deficit_warning: <AlertTriangle className="size-4" />,
};

function SavingsPlanCard() {
  const plan = useApi(api.savings);
  if (plan.error) {
    return (
      <Card title="Savings plan" className="lg:col-span-2">
        <p className="text-[14px] text-ink-2">
          {plan.error.toLowerCase().includes("no transactions") ? "Import some transactions to get savings suggestions." : plan.error}
        </p>
      </Card>
    );
  }
  if (!plan.data) return <Skeleton className="h-72 lg:col-span-2" />;
  const p = plan.data;
  return (
    <Card className="lg:col-span-2">
      <p className="text-[13px] font-medium text-ink-2">You could save about</p>
      <p className="hero-figure mt-1">
        {cad(p.potential_monthly_savings)}
        <span className="text-[20px] font-medium tracking-normal text-ink-2"> a month</span>
      </p>
      <p className="mt-2 text-[14px] text-ink-2">
        From trimming flexible spending and reviewing subscriptions, based on {monthLabel(p.start.slice(0, 7))} to{" "}
        {monthLabel(p.end.slice(0, 7))} ({p.months} month{p.months === 1 ? "" : "s"}). Rent, utilities and other
        essentials are never suggested as cuts.
      </p>
      <div className="mt-6 grid grid-cols-1 gap-4 border-t border-hairline pt-5 sm:grid-cols-3">
        <StatTile label="Avg. income" value={cad(p.average_monthly_income, { whole: true })} />
        <StatTile label="Avg. spending" value={cad(p.average_monthly_spending, { whole: true })} />
        <StatTile label="Avg. surplus" value={cad(p.average_monthly_surplus, { whole: true })} />
      </div>
      <ul className="mt-6 flex flex-col gap-2">
        {p.suggestions.map((s) => (
          <li
            key={s.title}
            className={`flex items-start gap-3 rounded-[14px] p-3.5 ${s.kind === "deficit_warning" ? "bg-warning-soft" : "bg-surface-2"}`}
          >
            <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-[10px] bg-surface text-accent-ink">{SUGGESTION_ICON[s.kind]}</span>
            <span className="min-w-0 flex-1">
              <span className="block text-[14px] font-semibold">{s.title}</span>
              <span className="block text-[13px] text-ink-2">{s.detail}</span>
            </span>
            {s.kind !== "deficit_warning" && <span className="tabular shrink-0 text-[14px] font-semibold">{cad(s.monthly_amount)}/mo</span>}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-[13px] text-ink-3">“Save your surplus” is what's left over now, so it isn't added to the total above.</p>
    </Card>
  );
}

function GoalForm({ goal, onDone }: { goal: Goal | "new"; onDone: (msg: string) => void }) {
  const editing = goal !== "new";
  const [draft, setDraft] = useState({
    name: editing ? goal.name : "",
    target_amount: editing ? goal.target_amount : "",
    saved_amount: editing ? goal.saved_amount : "",
    target_date: editing ? (goal.target_date ?? "") : "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const set = (patch: Partial<typeof draft>) => {
    setError(undefined);
    setDraft({ ...draft, ...patch });
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    const body = { ...draft, saved_amount: draft.saved_amount || "0", target_date: draft.target_date || null };
    try {
      if (editing) await api.updateGoal(goal.id, body);
      else await api.createGoal(body);
      onDone(editing ? "Goal updated" : "Goal added");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <Field label="Goal">
        {(id) => <TextInput id={id} required maxLength={60} placeholder="Emergency fund" value={draft.name} onChange={(e) => set({ name: e.target.value })} />}
      </Field>
      <div className="grid grid-cols-2 gap-4">
        <Field label="Target (CAD)">
          {(id) => <TextInput id={id} required inputMode="decimal" pattern="[0-9]+(\.[0-9]{1,2})?" value={draft.target_amount} onChange={(e) => set({ target_amount: e.target.value })} />}
        </Field>
        <Field label="Saved so far (CAD)">
          {(id) => <TextInput id={id} inputMode="decimal" pattern="[0-9]+(\.[0-9]{1,2})?" placeholder="0.00" value={draft.saved_amount} onChange={(e) => set({ saved_amount: e.target.value })} />}
        </Field>
      </div>
      <Field label="Target date" hint="Optional. Used to work out the monthly saving needed.">
        {(id, d) => <TextInput id={id} aria-describedby={d} type="date" value={draft.target_date} onChange={(e) => set({ target_date: e.target.value })} />}
      </Field>
      <InlineError message={error} />
      <div className="flex justify-end">
        <Button type="submit" loading={busy}>{editing ? "Save goal" : "Add goal"}</Button>
      </div>
    </form>
  );
}

function BudgetsCard() {
  const budgets = useApi(api.budgets);
  const categories = useApi(api.categories);
  const shell = useOptionalShell();
  const toast = useToast();
  const [rows, setRows] = useState<{ category: string; monthly_limit: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const saving = useRef(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    if (budgets.data) setRows(budgets.data.map((b) => ({ category: b.category, monthly_limit: b.monthly_limit })));
  }, [budgets.data]);

  async function save() {
    if (saving.current) return;
    saving.current = true;
    setBusy(true);
    setError(undefined);
    try {
      budgets.setData(await api.saveBudgets(rows.filter((r) => r.category && r.monthly_limit)));
      await api.runAlerts();
      shell?.refreshBadges();
      toast("Budgets saved");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      saving.current = false;
      setBusy(false);
    }
  }

  const spending = new Map(budgets.data?.map((b) => [b.category, b]));
  const unused = (categories.data ?? []).filter((c) => !["Income", "Transfer"].includes(c) && !rows.some((r) => r.category === c));
  return (
    <Card id="budgets" className="scroll-mt-24 lg:col-span-3" title="Monthly budgets" subtitle="An alert appears at 80% and again when a budget is exceeded.">
      {budgets.error ? (
        <ErrorState message={budgets.error} onRetry={budgets.reload} />
      ) : !budgets.data ? (
        <Skeleton className="h-40" />
      ) : (
        <>
          <ul className="flex flex-col divide-y divide-hairline">
            {rows.map((row, i) => {
              const current = spending.get(row.category);
              return (
                <li key={i} className="grid grid-cols-[1fr_130px_32px] items-center gap-3 py-3 sm:grid-cols-[180px_130px_1fr_32px]">
                  <Select aria-label="Category" value={row.category} onChange={(e) => { setError(undefined); setRows(rows.map((r, j) => (j === i ? { ...r, category: e.target.value } : r))); }}>
                    {[row.category, ...unused].filter(Boolean).map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </Select>
                  <TextInput aria-label={`${row.category} monthly limit`} inputMode="decimal" value={row.monthly_limit}
                    onChange={(e) => { setError(undefined); setRows(rows.map((r, j) => (j === i ? { ...r, monthly_limit: e.target.value } : r))); }} />
                  <div className="hidden sm:block">
                    {current && (
                      <>
                        <Meter share={current.share_used} status={budgetStatus(current)} label={`${row.category}: ${percent(current.share_used)} used`} />
                        <p className="mt-1 text-[13px] text-ink-3">{cad(current.spent_this_month)} spent this month · {percent(current.share_used)}</p>
                      </>
                    )}
                  </div>
                  <button aria-label={`Remove ${row.category} budget`} onClick={() => setRows(rows.filter((_, j) => j !== i))}
                    className="grid size-8 place-items-center rounded-full text-ink-3 hover:bg-surface-2 hover:text-ink">
                    <X className="size-4" />
                  </button>
                </li>
              );
            })}
          </ul>
          <InlineError message={error} />
          <div className="mt-4 flex flex-wrap gap-2">
            <Button variant="secondary" icon={<Plus className="size-4" />} disabled={!unused.length}
              onClick={() => setRows([...rows, { category: unused[0], monthly_limit: "" }])}>
              Add budget
            </Button>
            <Button loading={busy} onClick={save}>Save budgets</Button>
          </div>
        </>
      )}
    </Card>
  );
}

export default function SavingsPage() {
  const goals = useApi(api.goals);
  const toast = useToast();
  const [editing, setEditing] = useState<Goal | "new" | null>(null);

  const done = (msg: string) => {
    setEditing(null);
    void goals.reload();
    toast(msg);
  };

  async function remove(goal: Goal) {
    await api.deleteGoal(goal.id);
    done("Goal removed");
  }

  return (
    <>
      <PageHeader title="Savings & goals" subtitle="Suggestions are calculated from your own spending, never guessed." />
      <div className="grid gap-5 lg:grid-cols-3">
        <SavingsPlanCard />
        <Card title="Goals" className="h-fit" action={<Button size="sm" variant="secondary" icon={<Plus className="size-3.5" />} onClick={() => setEditing("new")}>Add</Button>}>
          {goals.error ? (
            <ErrorState message={goals.error} onRetry={goals.reload} />
          ) : !goals.data ? (
            <Skeleton className="h-40" />
          ) : goals.data.length === 0 ? (
            <EmptyState icon={<Target className="size-6" />} title="No goals yet" message="An emergency fund, a trip home, next term's tuition." />
          ) : (
            <ul className="flex flex-col gap-5">
              {goals.data.map((g) => (
                <li key={g.id}>
                  <div className="flex items-baseline justify-between gap-2">
                    <button className="text-left text-[15px] font-semibold hover:text-accent-ink" onClick={() => setEditing(g)}>
                      {g.name}
                    </button>
                    <span className="tabular text-[13px] text-ink-2">{percent(g.progress)}</span>
                  </div>
                  <div className="my-2">
                    <Meter share={g.progress} status={g.progress >= 1 ? "good" : "info"} label={`${g.name}: ${percent(g.progress)} saved`} />
                  </div>
                  <p className="text-[13px] text-ink-2">
                    {cad(g.saved_amount, { whole: true })} of {cad(g.target_amount, { whole: true })}
                    {g.target_date && ` by ${longDate(g.target_date)}`}
                  </p>
                  {g.monthly_needed && Number(g.remaining) > 0 && (
                    <p className="text-[13px] font-medium text-accent-ink">
                      Save {cad(g.monthly_needed)} a month for {g.months_left} month{g.months_left === 1 ? "" : "s"} to get there.
                    </p>
                  )}
                  <div className="mt-1 flex gap-1">
                    <Button size="sm" variant="plain" className="-ml-3" onClick={() => setEditing(g)}>Update</Button>
                    <Button size="sm" variant="plain" className="text-ink-3" icon={<Trash2 className="size-3.5" />} onClick={() => remove(g)} aria-label={`Delete ${g.name}`} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
        <BudgetsCard />
      </div>
      <Sheet open={editing !== null} onClose={() => setEditing(null)} title={editing === "new" ? "New goal" : "Update goal"}>
        {editing !== null && <GoalForm key={editing === "new" ? "new" : editing.id} goal={editing} onDone={done} />}
      </Sheet>
    </>
  );
}
