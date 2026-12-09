// Accounts: chequing, savings, GIC and credit balances; add, edit or delete an account.

import { CreditCard, Landmark, Lock, Plus, PiggyBank, Wallet } from "lucide-react";
import type { FormEvent, ReactNode } from "react";
import { useState } from "react";

import { Sheet } from "../../components/Sheet";
import { useToast } from "../../components/Toast";
import { Button, Card, EmptyState, ErrorState, Field, InlineError, LoadingCards, PageHeader, Select, StatusPill, TextInput } from "../../components/ui";
import { api } from "../../lib/api";
import { cad, daysUntil, longDate } from "../../lib/format";
import { useShell } from "../../lib/shell";
import type { Account, AccountKind } from "../../lib/types";
import { useApi } from "../../lib/useApi";

const KINDS: { kind: AccountKind; label: string; icon: ReactNode; note: string }[] = [
  { kind: "chequing", label: "Chequing", icon: <Wallet className="size-5" />, note: "Everyday spending" },
  { kind: "savings", label: "Savings", icon: <PiggyBank className="size-5" />, note: "Money set aside" },
  { kind: "gic", label: "GIC", icon: <Lock className="size-5" />, note: "Savings locked in until a set date" },
  { kind: "credit", label: "Credit card", icon: <CreditCard className="size-5" />, note: "Balance owed" },
];

type Draft = { name: string; kind: AccountKind; institution: string; balance: string; interest_rate: string; maturity_date: string };

const EMPTY: Draft = { name: "", kind: "chequing", institution: "", balance: "", interest_rate: "", maturity_date: "" };

function AccountForm({ account, onDone }: { account: Account | "new"; onDone: (message: string) => void }) {
  const editing = account !== "new";
  const [draft, setDraft] = useState<Draft>(
    editing
      ? {
          name: account.name,
          kind: account.kind,
          institution: account.institution,
          balance: account.balance,
          interest_rate: account.interest_rate?.toString() ?? "",
          maturity_date: account.maturity_date ?? "",
        }
      : EMPTY,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const set = (patch: Partial<Draft>) => {
    setError(undefined);
    setDraft({ ...draft, ...patch });
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    const body = {
      name: draft.name,
      institution: draft.institution,
      balance: draft.balance || "0",
      interest_rate: draft.interest_rate ? Number(draft.interest_rate) : null,
      maturity_date: draft.kind === "gic" && draft.maturity_date ? draft.maturity_date : null,
    };
    try {
      if (editing) await api.updateAccount(account.id, body);
      else await api.createAccount({ ...body, kind: draft.kind });
      onDone(editing ? "Account updated" : "Account added");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  }

  return (
    <form id="account-form" onSubmit={submit} className="flex flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Name">
          {(id) => <TextInput id={id} required maxLength={60} value={draft.name} onChange={(e) => set({ name: e.target.value })} placeholder="Everyday chequing" />}
        </Field>
        <Field label="Type" hint={editing ? "The type can't change after creation." : undefined}>
          {(id, d) => (
            <Select id={id} aria-describedby={d} disabled={editing} value={draft.kind} onChange={(e) => set({ kind: e.target.value as AccountKind })}>
              {KINDS.map((k) => (
                <option key={k.kind} value={k.kind}>
                  {k.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      <Field label="Bank or institution">
        {(id) => <TextInput id={id} maxLength={60} value={draft.institution} onChange={(e) => set({ institution: e.target.value })} placeholder="Demo Bank" />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={draft.kind === "credit" ? "Amount owed (CAD)" : "Balance (CAD)"}>
          {(id) => (
            <TextInput id={id} inputMode="decimal" pattern="-?[0-9]+(\.[0-9]{1,2})?" title="A number with up to two decimals"
              value={draft.balance} onChange={(e) => set({ balance: e.target.value })} placeholder="0.00" />
          )}
        </Field>
        <Field label="Interest rate (% a year)" hint="Optional">
          {(id, d) => (
            <TextInput id={id} aria-describedby={d} inputMode="decimal" type="number" min={0} max={100} step={0.01}
              value={draft.interest_rate} onChange={(e) => set({ interest_rate: e.target.value })} />
          )}
        </Field>
      </div>
      {draft.kind === "gic" && (
        <Field label="Maturity date" hint="The date your money is unlocked. You'll get an alert 30 days before.">
          {(id, d) => <TextInput id={id} aria-describedby={d} type="date" value={draft.maturity_date} onChange={(e) => set({ maturity_date: e.target.value })} />}
        </Field>
      )}
      <InlineError message={error} />
      <div className="flex justify-end gap-2 pt-2">
        <Button type="submit" loading={busy}>
          {editing ? "Save changes" : "Add account"}
        </Button>
      </div>
    </form>
  );
}

export default function AccountsPage() {
  const { data, error, reload } = useApi(api.accounts);
  const worth = useApi(api.netWorth);
  const { refreshBadges } = useShell();
  const toast = useToast();
  const [editing, setEditing] = useState<Account | "new" | null>(null);
  const [deleting, setDeleting] = useState<Account | null>(null);
  const [busy, setBusy] = useState(false);

  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data) return <LoadingCards />;

  const done = (message: string) => {
    setEditing(null);
    void reload();
    void worth.reload();
    refreshBadges();
    toast(message);
  };

  async function confirmDelete() {
    if (!deleting) return;
    setBusy(true);
    try {
      await api.deleteAccount(deleting.id);
      setDeleting(null);
      done("Account deleted");
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Accounts"
        subtitle={data.length ? `Net worth ${worth.data ? cad(worth.data.net_worth) : "…"} across ${data.length} account${data.length === 1 ? "" : "s"}` : "Record what you hold so the dashboard can add it up."}
        actions={<Button icon={<Plus className="size-4" />} onClick={() => setEditing("new")}>Add account</Button>}
      />

      {data.length === 0 ? (
        <Card>
          <EmptyState icon={<Landmark className="size-6" />} title="No accounts yet" message="Add a chequing account to import transactions into, then savings or GICs."
            action={<Button onClick={() => setEditing("new")}>Add account</Button>} />
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {KINDS.flatMap((k) =>
            data
              .filter((a) => a.kind === k.kind)
              .map((a) => {
                const days = a.maturity_date ? daysUntil(a.maturity_date) : null;
                return (
                  <Card key={a.id} as="article" className="flex flex-col">
                    <div className="flex items-center gap-2.5">
                      <span className="grid size-10 shrink-0 place-items-center rounded-[12px] bg-accent-soft text-accent-ink">{k.icon}</span>
                      <span className="min-w-0 text-[13px] leading-tight">
                        <span className="block font-medium text-ink-2">{k.label}</span>
                        <span className="block text-ink-3">{k.note}</span>
                      </span>
                    </div>
                    <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                      <p className="text-[15px] font-semibold">{a.name}</p>
                      {days !== null && days >= 0 && days <= 30 && (
                        <StatusPill status="warning">
                          {days === 0 ? "Matures today" : days === 1 ? "Matures tomorrow" : `Matures in ${days} days`}
                        </StatusPill>
                      )}
                    </div>
                    <p className="text-[13px] text-ink-3">{a.institution || "—"}</p>
                    <p className="tabular mt-3 whitespace-nowrap text-[28px] font-semibold tracking-tight">{cad(a.balance)}</p>
                    <p className="mt-1 flex-1 text-[13px] text-ink-2">
                      {[a.interest_rate !== null && `${a.interest_rate}% a year`, a.maturity_date && `matures ${longDate(a.maturity_date)}`]
                        .filter(Boolean)
                        .join(" · ") || " "}
                    </p>
                    <div className="mt-4 flex gap-2 border-t border-hairline pt-3">
                      <Button size="sm" variant="secondary" onClick={() => setEditing(a)}>Edit</Button>
                      <Button size="sm" variant="plain" className="text-critical-ink hover:bg-critical-soft" onClick={() => setDeleting(a)}>
                        Delete
                      </Button>
                    </div>
                  </Card>
                );
              }),
          )}
        </div>
      )}

      <Sheet open={editing !== null} onClose={() => setEditing(null)} title={editing === "new" ? "Add account" : "Edit account"}>
        {editing !== null && <AccountForm key={editing === "new" ? "new" : editing.id} account={editing} onDone={done} />}
      </Sheet>
      <Sheet
        open={deleting !== null}
        onClose={() => setDeleting(null)}
        title={`Delete ${deleting?.name ?? "account"}?`}
        subtitle="Its transactions are deleted too. This can't be undone."
        footer={
          <>
            <Button variant="secondary" onClick={() => setDeleting(null)}>Cancel</Button>
            <Button variant="danger" loading={busy} onClick={confirmDelete}>Delete account</Button>
          </>
        }
      >
        {null}
      </Sheet>
    </>
  );
}
