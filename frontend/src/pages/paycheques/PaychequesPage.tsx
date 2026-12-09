// Paycheques: where gross pay goes (tax, CPP, EI, take-home), year to date, and each pay stub.

import { GraduationCap, Plus, Receipt, Trash2 } from "lucide-react";
import type { FormEvent } from "react";
import { useState } from "react";
import { Link } from "react-router";

import { SegmentedBar } from "../../components/charts/SegmentedBar";
import { Sheet } from "../../components/Sheet";
import { useToast } from "../../components/Toast";
import { Button, Card, EmptyState, ErrorState, Field, InlineError, LoadingCards, PageHeader, StatTile, TextInput } from "../../components/ui";
import { api } from "../../lib/api";
import { cad, longDate, percent, toNumber } from "../../lib/format";
import { useApi } from "../../lib/useApi";

const EXPLAIN: Record<string, { text: string; ask: string }> = {
  "Income tax": {
    text: "Federal and Ontario income tax your employer withholds and sends to the CRA. If too much was withheld, you get the difference back when you file.",
    ask: "What is on my T4 slip?",
  },
  "CPP contributions": {
    text: "Canada Pension Plan contributions. They build your future CPP pension, and your employer pays a matching amount.",
    ask: "What does box 16 on a T4 mean?",
  },
  "EI premiums": {
    text: "Employment Insurance premiums. They fund benefits if you lose your job or take sickness or parental leave.",
    ask: "What does box 18 on a T4 mean?",
  },
};

const FIELDS = [
  ["gross", "Gross pay"],
  ["income_tax", "Income tax"],
  ["cpp", "CPP"],
  ["ei", "EI"],
  ["other_deductions", "Other deductions"],
] as const;

function toCents(value: string): number {
  return Math.round(toNumber(value) * 100);
}

function PaychequeForm({ onDone }: { onDone: () => void }) {
  const [draft, setDraft] = useState<Record<string, string>>({ employer: "", pay_date: "", gross: "", income_tax: "", cpp: "", ei: "", other_deductions: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const netCents = toCents(draft.gross) - FIELDS.slice(1).reduce((s, [k]) => s + toCents(draft[k]), 0);
  const net = netCents / 100;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      const body = Object.fromEntries(Object.entries(draft).map(([k, v]) => [k, v || "0"]));
      await api.createPaycheque(body);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Employer">
          {(id) => <TextInput id={id} required maxLength={60} value={draft.employer} onChange={(e) => setDraft({ ...draft, employer: e.target.value })} />}
        </Field>
        <Field label="Pay date">
          {(id) => <TextInput id={id} required type="date" value={draft.pay_date} onChange={(e) => setDraft({ ...draft, pay_date: e.target.value })} />}
        </Field>
      </div>
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        {FIELDS.map(([key, label]) => (
          <Field key={key} label={label}>
            {(id) => (
              <TextInput id={id} required={key === "gross"} inputMode="decimal" pattern="[0-9]+(\.[0-9]{1,2})?" title="A number with up to two decimals"
                placeholder="0.00" value={draft[key]} onChange={(e) => setDraft({ ...draft, [key]: e.target.value })} />
            )}
          </Field>
        ))}
      </div>
      <div className="flex items-center justify-between rounded-[14px] bg-surface-2 px-4 py-3">
        <span className="text-[14px] text-ink-2">Net pay (computed)</span>
        <span className={`tabular text-[20px] font-semibold ${net < 0 ? "text-critical-ink" : ""}`}>{cad(net)}</span>
      </div>
      {net < 0 && (
        <p id="paycheque-net-hint" className="text-[13px] text-critical-ink">
          Deductions add up to more than gross pay. Check the amounts to add this paycheque.
        </p>
      )}
      <InlineError message={error} />
      <div className="flex justify-end">
        <Button type="submit" loading={busy} disabled={net < 0} aria-describedby={net < 0 ? "paycheque-net-hint" : undefined}>
          Add paycheque
        </Button>
      </div>
    </form>
  );
}

export default function PaychequesPage() {
  const stubs = useApi(api.paycheques);
  const year = new Date().getFullYear();
  const summary = useApi(() => api.paychequeSummary(year), [stubs.data]);
  const toast = useToast();
  const [adding, setAdding] = useState(false);

  if (stubs.error) return <ErrorState message={stubs.error} onRetry={stubs.reload} />;
  if (!stubs.data) return <LoadingCards />;
  const s = summary.data;

  async function remove(id: number) {
    await api.deletePaycheque(id);
    void stubs.reload();
    toast("Paycheque removed");
  }

  return (
    <>
      <PageHeader
        title="Paycheques"
        subtitle="Where your gross pay goes before it reaches your account."
        actions={<Button icon={<Plus className="size-4" />} onClick={() => setAdding(true)}>Add paycheque</Button>}
      />
      {stubs.data.length === 0 ? (
        <Card>
          <EmptyState icon={<Receipt className="size-6" />} title="No paycheques yet" message="Copy the numbers from a pay stub to see what's deducted and why."
            action={<Button onClick={() => setAdding(true)}>Add paycheque</Button>} />
        </Card>
      ) : (
        <div className="grid gap-5 lg:grid-cols-3">
          <Card className="lg:col-span-2" title={`${s?.year ?? year} so far`} subtitle={s ? `${s.count} paycheque${s.count === 1 ? "" : "s"}` : undefined}>
            {s && s.count > 0 ? (
              <>
                <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <StatTile label="Gross pay" value={cad(s.gross, { whole: true })} />
                  <StatTile label="Take-home" value={cad(s.net, { whole: true })} />
                  <StatTile label="You keep" value={percent(s.take_home_share)} hint="of gross pay" />
                </div>
                <SegmentedBar
                  label="Gross pay split"
                  parts={[{ label: "Take-home", amount: s.net }, ...s.deductions.map((d) => ({ label: d.name, amount: d.amount }))]}
                />
              </>
            ) : (
              <p className="text-[14px] text-ink-2">No paycheques dated this year yet.</p>
            )}
          </Card>
          <Card title="What the deductions are">
            <ul className="flex flex-col gap-4">
              {Object.entries(EXPLAIN).map(([name, e]) => (
                <li key={name}>
                  <p className="text-[14px] font-semibold">{name}</p>
                  <p className="text-[13px] text-ink-2">{e.text}</p>
                  <Link to={`/tax?q=${encodeURIComponent(e.ask)}`} className="mt-1 inline-flex items-center gap-1 text-[13px] font-medium text-accent-ink">
                    <GraduationCap className="size-3.5" aria-hidden /> {e.ask}
                  </Link>
                </li>
              ))}
            </ul>
          </Card>
          <Card flush className="lg:col-span-3" title={undefined}>
            <div className="overflow-x-auto">
              <table className="tabular w-full min-w-[640px] text-[14px]">
                <thead className="text-left text-[12px] text-ink-3">
                  <tr className="border-b border-hairline">
                    <th className="px-6 py-3 font-medium">Pay date</th>
                    <th className="py-3 font-medium">Employer</th>
                    {["Gross", "Tax", "CPP", "EI", "Other", "Net"].map((h) => (
                      <th key={h} className="py-3 text-right font-medium">{h}</th>
                    ))}
                    <th className="px-6 py-3"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody>
                  {stubs.data.map((p) => (
                    <tr key={p.id} className="border-b border-hairline last:border-b-0">
                      <td className="px-6 py-3">{longDate(p.pay_date)}</td>
                      <td className="py-3">{p.employer}</td>
                      <td className="py-3 text-right">{cad(p.gross)}</td>
                      <td className="py-3 text-right text-ink-2">{cad(p.income_tax)}</td>
                      <td className="py-3 text-right text-ink-2">{cad(p.cpp)}</td>
                      <td className="py-3 text-right text-ink-2">{cad(p.ei)}</td>
                      <td className="py-3 text-right text-ink-2">{cad(p.other_deductions)}</td>
                      <td className="py-3 text-right font-semibold">{cad(p.net)}</td>
                      <td className="px-6 py-3 text-right">
                        <button onClick={() => remove(p.id)} aria-label={`Delete paycheque of ${longDate(p.pay_date)}`}
                          className="grid size-8 place-items-center rounded-full text-ink-3 hover:bg-critical-soft hover:text-critical-ink">
                          <Trash2 className="size-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
      <Sheet open={adding} onClose={() => setAdding(false)} title="Add paycheque" subtitle="Copy the amounts from your pay stub.">
        {adding && (
          <PaychequeForm
            onDone={() => {
              setAdding(false);
              void stubs.reload();
              toast("Paycheque added");
            }}
          />
        )}
      </Sheet>
    </>
  );
}
