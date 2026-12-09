// Import a bank CSV: pick the account, drop the file, read the report (rows imported, duplicates
// skipped, lines that couldn't be read, and how many need a category check).

import { CheckCircle2, FileUp, Inbox } from "lucide-react";
import type { DragEvent } from "react";
import { useRef, useState } from "react";

import { Sheet } from "../../components/Sheet";
import { Button, Field, InlineError, Select, cx } from "../../components/ui";
import { api } from "../../lib/api";
import type { Account, ImportReport } from "../../lib/types";

export function ImportSheet({
  open,
  accounts,
  onClose,
  onImported,
  onReview,
}: {
  open: boolean;
  accounts: Account[];
  onClose: () => void;
  onImported: (report: ImportReport) => void;
  onReview: () => void;
}) {
  const importable = accounts.filter((a) => a.kind !== "gic");
  const [accountId, setAccountId] = useState<number | undefined>(importable[0]?.id);
  const [file, setFile] = useState<File>();
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [report, setReport] = useState<ImportReport>();
  const input = useRef<HTMLInputElement>(null);
  const selectedAccount = accountId ?? importable[0]?.id;

  function close() {
    setFile(undefined);
    setReport(undefined);
    setError(undefined);
    onClose();
  }

  function pick(files: FileList | null) {
    const chosen = files?.[0];
    if (!chosen) return;
    setError(chosen.name.toLowerCase().endsWith(".csv") ? undefined : "Choose a .csv file exported from your bank.");
    setFile(chosen);
  }

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    pick(event.dataTransfer.files);
  }

  async function upload() {
    if (!file || !selectedAccount) return;
    setBusy(true);
    setError(undefined);
    try {
      const result = await api.importCsv(file, selectedAccount);
      setReport(result);
      onImported(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet
      open={open}
      onClose={close}
      title={report ? "Import finished" : "Import transactions"}
      subtitle={report ? report.filename : "A CSV export from your bank's website. Synthetic data only."}
      footer={
        report ? (
          <>
            {report.needs_review > 0 && (
              <Button variant="secondary" onClick={() => { close(); onReview(); }}>
                Review {report.needs_review} now
              </Button>
            )}
            <Button onClick={close}>Done</Button>
          </>
        ) : (
          <>
            <Button variant="secondary" onClick={close}>Cancel</Button>
            <Button loading={busy} disabled={!file || !selectedAccount || !!error} onClick={upload}>
              Import
            </Button>
          </>
        )
      }
    >
      {report ? (
        <div className="flex flex-col gap-4">
          <div className="flex items-center gap-3 rounded-[14px] bg-good-soft p-4 text-good-ink">
            <CheckCircle2 className="size-6 shrink-0" aria-hidden />
            <p className="text-[15px] font-semibold">
              {report.imported} transaction{report.imported === 1 ? "" : "s"} added
            </p>
          </div>
          <dl className="grid grid-cols-3 gap-3 text-center">
            {[
              ["Already imported", report.duplicates],
              ["Need a check", report.needs_review],
              ["Couldn't read", report.errors.length],
            ].map(([label, value]) => (
              <div key={label} className="rounded-[14px] bg-surface-2 p-3">
                <dd className="text-[22px] font-semibold">{value}</dd>
                <dt className="text-[13px] text-ink-2">{label}</dt>
              </div>
            ))}
          </dl>
          {report.errors.length > 0 && (
            <div>
              <p className="mb-2 text-[13px] font-medium text-ink-2">Skipped lines (fix them in the file and import again):</p>
              <ul className="max-h-40 overflow-y-auto rounded-[12px] bg-surface-2 p-3 font-mono text-[12px]">
                {report.errors.map((e) => (
                  <li key={e.line}>
                    Line {e.line}: {e.message}
                  </li>
                ))}
              </ul>
            </div>
          )}
          <p className="text-[13px] text-ink-3">
            Read columns {Object.values(report.columns).map((c) => `“${c}”`).join(", ")}; dates as {report.date_format.replaceAll("%", "")}.
            Re-importing the same file skips rows already stored.
          </p>
        </div>
      ) : importable.length === 0 ? (
        <p className="flex items-center gap-2 text-[14px] text-ink-2">
          <Inbox className="size-4" aria-hidden /> Add a chequing, savings or credit account first (Accounts).
        </p>
      ) : (
        <div className="flex flex-col gap-4">
          <Field label="Into account">
            {(id) => (
              <Select id={id} value={selectedAccount} onChange={(e) => setAccountId(Number(e.target.value))}>
                {importable.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <button
            type="button"
            onClick={() => input.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            className={cx(
              "flex flex-col items-center gap-2 rounded-[16px] border-2 border-dashed px-6 py-10 text-center transition",
              dragging ? "border-accent bg-accent-soft" : "border-hairline-strong hover:bg-surface-2",
            )}
          >
            <FileUp className="size-8 text-accent-ink" aria-hidden />
            <span className="text-[15px] font-semibold">{file ? file.name : "Drop a CSV here, or browse"}</span>
            <span className="text-[13px] text-ink-2">
              {file ? `${(file.size / 1024).toFixed(1)} KB` : "Date, description and amount (or debit/credit) columns. Up to 2 MB."}
            </span>
          </button>
          <input ref={input} type="file" accept=".csv,text/csv" className="sr-only" aria-label="CSV file" onChange={(e) => pick(e.target.files)} />
          <InlineError message={error} />
        </div>
      )}
    </Sheet>
  );
}
