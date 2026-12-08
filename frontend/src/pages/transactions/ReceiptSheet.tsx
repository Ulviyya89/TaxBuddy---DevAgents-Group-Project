// Scan a receipt: the vision model reads the date, store and total from a photo, the
// classifier suggests a category, and the user checks every field before saving.

import { Camera } from "lucide-react";
import { useRef, useState } from "react";

import { Sheet } from "../../components/Sheet";
import { Button, Field, InlineError, Select, TextInput } from "../../components/ui";
import { api } from "../../lib/api";
import { percent } from "../../lib/format";
import type { Account, ReceiptDraft, Transaction } from "../../lib/types";

function categoryHint(draft: ReceiptDraft): string | undefined {
  if (!draft.category || draft.confidence === null) return undefined;
  const sure = `${percent(draft.confidence)} sure`;
  return draft.needs_review
    ? `Is it ${draft.category}? The classifier is only ${sure}, so please choose.`
    : `Suggested from the store name (${sure}).`;
}

const today = () => new Date().toLocaleDateString("en-CA");

export function ReceiptSheet({
  open,
  accounts,
  categories,
  visionEnabled = true,
  onClose,
  onSaved,
}: {
  open: boolean;
  accounts: Account[];
  categories: string[];
  visionEnabled?: boolean;
  onClose: () => void;
  onSaved: (transaction: Transaction) => void;
}) {
  const usable = accounts.filter((a) => a.kind !== "gic");
  const [accountId, setAccountId] = useState<number>();
  const [draft, setDraft] = useState<ReceiptDraft>();
  const [date, setDate] = useState("");
  const [description, setDescription] = useState("");
  const [paid, setPaid] = useState("");
  const [category, setCategory] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const input = useRef<HTMLInputElement>(null);
  const account = accountId ?? usable[0]?.id;

  function close() {
    setDraft(undefined);
    setError(undefined);
    onClose();
  }

  async function scan(files: FileList | null) {
    const photo = files?.[0];
    if (!photo) return;
    setBusy(true);
    setError(undefined);
    try {
      const read = await api.scanReceipt(photo);
      setDraft(read);
      setDate(read.date ?? today());
      setDescription(read.description ?? "");
      setPaid(read.amount.replace("-", ""));
      setCategory(read.needs_review ? "" : (read.category ?? ""));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
    }
  }

  const cleanPaid = paid.trim().replace(/^[$,\s]+/, "").replaceAll(",", "");

  async function save() {
    if (!account) return;
    setBusy(true);
    setError(undefined);
    try {
      const saved = await api.addTransaction({
        account_id: account,
        date,
        description,
        amount: `-${cleanPaid}`,
        category,
      });
      setDraft(undefined);
      onSaved(saved);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const complete = date && description.trim() && Number(cleanPaid) > 0 && category && account;
  const canScan = usable.length > 0 && visionEnabled;
  return (
    <Sheet
      open={open}
      onClose={close}
      title={draft ? "Check the receipt" : "Scan a receipt"}
      subtitle={
        draft
          ? `Read by ${draft.model}. Fix anything it got wrong before saving.`
          : "Your photo is read to fill in the store, date and total, and isn't stored. Synthetic receipts only."
      }
      footer={
        <>
          <Button variant="secondary" onClick={close}>Cancel</Button>
          {draft ? (
            <Button loading={busy} disabled={!complete} onClick={save}>Save transaction</Button>
          ) : (
            <Button loading={busy} disabled={!canScan} icon={<Camera className="size-4" />} onClick={() => input.current?.click()}>
              Choose photo
            </Button>
          )}
        </>
      }
    >
      <div className="flex flex-col gap-4">
        <input
          ref={input}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          capture="environment"
          className="sr-only"
          aria-label="Receipt photo"
          onChange={(e) => void scan(e.target.files)}
        />
        {draft ? (
          <>
            <Field label="Account">
              {(id) => (
                <Select id={id} value={account} onChange={(e) => setAccountId(Number(e.target.value))}>
                  {usable.map((a) => (
                    <option key={a.id} value={a.id}>{a.name}</option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label="Date" hint={draft.date ? undefined : "The date wasn't clear on the photo; today is filled in."}>
              {(id, d) => <TextInput id={id} aria-describedby={d} type="date" value={date} max={today()} onChange={(e) => setDate(e.target.value)} />}
            </Field>
            <Field label="Store">
              {(id) => <TextInput id={id} value={description} maxLength={200} onChange={(e) => setDescription(e.target.value)} />}
            </Field>
            <Field label="Total paid (CAD)">
              {(id) => <TextInput id={id} inputMode="decimal" value={paid} onChange={(e) => setPaid(e.target.value)} />}
            </Field>
            <Field label="Category" hint={categoryHint(draft)}>
              {(id, d) => (
                <Select id={id} aria-describedby={d} value={category} onChange={(e) => setCategory(e.target.value)}>
                  <option value="">Choose a category</option>
                  {categories.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </Select>
              )}
            </Field>
          </>
        ) : !usable.length ? (
          <p className="rounded-[12px] bg-warning-soft px-3.5 py-2.5 text-[14px]">
            Add a chequing, savings or credit account before scanning receipts.
          </p>
        ) : !visionEnabled ? (
          <p className="rounded-[12px] bg-surface-2 px-3.5 py-3 text-[14px] text-ink-2">
            Receipt scanning isn't turned on for this setup yet. You can still import bank CSVs anytime, or check{" "}
            <strong className="font-medium text-ink">Settings</strong> to see how AI models are configured.
          </p>
        ) : (
          <p className="text-[14px] text-ink-2">
            Take or choose a clear photo of the whole receipt (JPEG, PNG or WebP, up to 5 MB). You'll check the date,
            store, total and category before anything is saved.
          </p>
        )}
        <InlineError message={error} />
      </div>
    </Sheet>
  );
}
