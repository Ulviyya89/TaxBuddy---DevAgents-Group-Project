// Transactions: import, review uncertain categories, search and filter, correct a category.

import { Camera, Check, FileUp, Search, X } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router";

import { useToast } from "../../components/Toast";
import { Button, Card, EmptyState, ErrorState, LoadingCards, PageHeader, SegmentedControl, Select, StatusPill, TextInput, cx } from "../../components/ui";
import { api } from "../../lib/api";
import { cad, longDate, monthLabel, percent, shortDate } from "../../lib/format";
import { useShell } from "../../lib/shell";
import type { Transaction } from "../../lib/types";
import { useApi } from "../../lib/useApi";
import { CategoryIcon } from "./categoryIcons";
import { ImportSheet } from "./ImportSheet";
import { ReceiptSheet } from "./ReceiptSheet";
import { TransactionSheet } from "./TransactionSheet";

const PAGE = 50;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

function validDate(raw: string | null): string {
  return raw && ISO_DATE.test(raw) ? raw : "";
}

function validAccountParam(raw: string | null): string {
  if (!raw) return "";
  const n = Number(raw);
  return Number.isInteger(n) && n > 0 ? String(n) : "";
}

function formatRange(start: string, end: string): string {
  if (start && end && start.slice(0, 7) === end.slice(0, 7) && start.endsWith("-01")) {
    const [y, m] = start.split("-").map(Number);
    const lastDay = String(new Date(y, m, 0).getDate()).padStart(2, "0");
    if (end.endsWith(`-${lastDay}`)) return monthLabel(start.slice(0, 7));
  }
  if (start && end) return `${shortDate(start)} – ${shortDate(end)}`;
  if (start) return `From ${shortDate(start)}`;
  return `Up to ${shortDate(end)}`;
}

function groupByDate(items: Transaction[]): [string, Transaction[]][] {
  const groups = new Map<string, Transaction[]>();
  for (const t of items) groups.set(t.date, [...(groups.get(t.date) ?? []), t]);
  return [...groups.entries()];
}

export default function TransactionsPage() {
  const [params, setParams] = useSearchParams();
  const { refreshBadges, adjustBadge } = useShell();
  const toast = useToast();
  const review = params.get("review") === "1";
  const urlQ = params.get("q") ?? "";
  const urlCategory = params.get("category") ?? "";
  const urlAccount = validAccountParam(params.get("account"));
  const urlStart = validDate(params.get("start"));
  const urlEnd = validDate(params.get("end"));

  const [q, setQ] = useState(urlQ);
  const [search, setSearch] = useState(urlQ);
  const [category, setCategory] = useState(urlCategory);
  const [accountId, setAccountId] = useState(urlAccount);
  const [start, setStart] = useState(urlStart);
  const [end, setEnd] = useState(urlEnd);
  const [extra, setExtra] = useState<Transaction[]>([]);
  const [loadingMore, setLoadingMore] = useState(false);
  const [confirming, setConfirming] = useState<Set<number>>(() => new Set());
  const [selected, setSelected] = useState<Transaction | null>(null);
  const [scanning, setScanning] = useState(false);

  useEffect(() => {
    setQ(urlQ);
    setSearch(urlQ);
    setCategory(urlCategory);
    setAccountId(urlAccount);
    setStart(urlStart);
    setEnd(urlEnd);
  }, [urlQ, urlCategory, urlAccount, urlStart, urlEnd]);

  useEffect(() => {
    const timer = setTimeout(() => setSearch(q), 250);
    return () => clearTimeout(timer);
  }, [q]);

  const accounts = useApi(api.accounts);
  const categories = useApi(api.categories);
  const status = useApi(api.status);
  const validCategoryOptions = useMemo(
    () => new Set(["", "Uncategorized", ...(categories.data ?? [])]),
    [categories.data],
  );
  const activeCategory = categories.data ? (validCategoryOptions.has(category) ? category : "") : category;
  const activeAccount = accounts.data
    ? accounts.data.some((a) => String(a.id) === accountId)
      ? accountId
      : ""
    : accountId;

  const list = useApi(
    () =>
      api.transactions({
        needs_review: review || undefined,
        q: search,
        category: activeCategory,
        account_id: activeAccount ? Number(activeAccount) : undefined,
        start: start || undefined,
        end: end || undefined,
        limit: PAGE,
        offset: 0,
      }),
    [review, search, activeCategory, activeAccount, start, end],
  );
  useEffect(() => {
    setExtra([]);
  }, [list.data]);

  const allItems = useMemo(() => [...(list.data?.items ?? []), ...extra], [list.data, extra]);
  const reviewCount = useApi(() => api.transactions({ needs_review: true, limit: 1 }), [list.data]);
  const groups = useMemo(() => groupByDate(allItems), [allItems]);

  async function loadMore() {
    if (loadingMore) return;
    setLoadingMore(true);
    try {
      const next = await api.transactions({
        needs_review: review || undefined,
        q: search,
        category: activeCategory,
        account_id: activeAccount ? Number(activeAccount) : undefined,
        start: start || undefined,
        end: end || undefined,
        limit: PAGE,
        offset: allItems.length,
      });
      setExtra((prev) => [...prev, ...next.items]);
    } catch (err) {
      toast(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setLoadingMore(false);
    }
  }

  function updateParam(key: string, value: string) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  }

  function clearDateRange() {
    const next = new URLSearchParams(params);
    next.delete("start");
    next.delete("end");
    setStart("");
    setEnd("");
    setParams(next, { replace: true });
  }

  function clearAllFilters() {
    const next = new URLSearchParams(params);
    for (const k of ["q", "category", "account", "start", "end"]) next.delete(k);
    setQ("");
    setSearch("");
    setCategory("");
    setAccountId("");
    setStart("");
    setEnd("");
    setParams(next, { replace: true });
  }

  const openImport = () => {
    const next = new URLSearchParams(params);
    next.set("import", "1");
    setParams(next);
  };

  const setMode = (mode: "all" | "review") => {
    const next = new URLSearchParams(params);
    if (mode === "review") next.set("review", "1");
    else next.delete("review");
    next.delete("import");
    setParams(next, { replace: true });
  };
  const closeImport = () => {
    const next = new URLSearchParams(params);
    next.delete("import");
    setParams(next, { replace: true });
  };

  function applyLocalUpdate(updatedTx: Transaction, wasReview: boolean) {
    if (list.data) {
      if (review && !updatedTx.needs_review) {
        const hadInHead = list.data.items.some((item) => item.id === updatedTx.id);
        list.setData({
          total: Math.max(0, list.data.total - 1),
          items: hadInHead ? list.data.items.filter((item) => item.id !== updatedTx.id) : list.data.items,
        });
        setExtra((prev) => prev.filter((item) => item.id !== updatedTx.id));
      } else {
        list.setData({
          ...list.data,
          items: list.data.items.map((item) => (item.id === updatedTx.id ? updatedTx : item)),
        });
        setExtra((prev) => prev.map((item) => (item.id === updatedTx.id ? updatedTx : item)));
      }
    }
    if (wasReview && !updatedTx.needs_review) {
      if (reviewCount.data) {
        reviewCount.setData({ ...reviewCount.data, total: Math.max(0, reviewCount.data.total - 1) });
      }
      adjustBadge("/transactions", -1);
    }
  }

  function updated(t: Transaction) {
    const wasReview = selected?.needs_review ?? false;
    setSelected(null);
    applyLocalUpdate(t, wasReview);
    refreshBadges();
    toast(`Saved as ${t.category}`);
  }

  async function quickConfirm(t: Transaction) {
    if (!t.category) return setSelected(t);
    if (confirming.has(t.id)) return;
    const prevList = list.data;
    const prevExtra = extra;
    const prevReview = reviewCount.data;
    setConfirming((prev) => new Set(prev).add(t.id));
    applyLocalUpdate({ ...t, needs_review: false, category_source: "user" }, t.needs_review);
    try {
      const saved = await api.setCategory(t.id, t.category);
      applyLocalUpdate(saved, false);
      refreshBadges();
      toast(`Saved as ${saved.category}`);
    } catch (err) {
      if (prevList) list.setData(prevList);
      setExtra(prevExtra);
      if (prevReview) reviewCount.setData(prevReview);
      refreshBadges();
      toast(err instanceof Error ? err.message : String(err), "error");
    } finally {
      setConfirming((prev) => {
        const next = new Set(prev);
        next.delete(t.id);
        return next;
      });
    }
  }

  const needs = reviewCount.data?.total ?? 0;
  return (
    <>
      <PageHeader
        title="Transactions"
        subtitle={list.data ? `${list.data.total.toLocaleString("en-CA")} ${review ? "waiting for review" : "in total"}` : " "}
        actions={
          <>
            <Button variant="secondary" icon={<Camera className="size-4" />} onClick={() => setScanning(true)}>
              Scan receipt
            </Button>
            <Button icon={<FileUp className="size-4" />} onClick={openImport}>
              Import CSV
            </Button>
          </>
        }
      />

      <div className="mb-5 flex flex-wrap items-center gap-3">
        <SegmentedControl
          label="Show"
          value={review ? "review" : "all"}
          onChange={setMode}
          options={[
            { value: "all", label: "All" },
            { value: "review", label: needs ? `Needs review · ${needs}` : "Needs review" },
          ]}
        />
        <div className="relative min-w-[200px] flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-ink-3" aria-hidden />
          <TextInput aria-label="Search descriptions" placeholder="Search" maxLength={100} className="pl-9" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <Select
          aria-label="Category"
          className="w-auto"
          value={activeCategory}
          onChange={(e) => {
            setCategory(e.target.value);
            updateParam("category", e.target.value);
          }}
        >
          <option value="">All categories</option>
          <option value="Uncategorized">Uncategorized</option>
          {categories.data?.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </Select>
        <Select
          aria-label="Account"
          className="w-auto"
          value={activeAccount}
          onChange={(e) => {
            setAccountId(e.target.value);
            updateParam("account", e.target.value);
          }}
        >
          <option value="">All accounts</option>
          {accounts.data?.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </Select>
      </div>

      {(start || end || search || activeCategory || activeAccount) && (
        <div className="mb-4 flex flex-wrap items-center gap-2">
          {(start || end) && (
            <button
              type="button"
              onClick={clearDateRange}
              className="inline-flex items-center gap-1.5 rounded-full bg-accent-soft px-3 py-1 text-[13px] font-medium text-accent-ink transition hover:brightness-95"
            >
              {formatRange(start, end)}
              <X className="size-3.5" aria-hidden />
              <span className="sr-only">Remove date filter</span>
            </button>
          )}
          <Button variant="plain" size="sm" className="h-8 px-2.5 text-[13px]" onClick={clearAllFilters}>
            Clear filters
          </Button>
        </div>
      )}

      {review && needs > 0 && (
        <p className="mb-4 text-[14px] text-ink-2">
          TaxBuddy wasn't sure what these are. Check each one: is the guess right? Until you confirm, they count as
          Uncategorized so a guess never affects your category budgets.
        </p>
      )}

      {list.error ? (
        <ErrorState message={list.error} onRetry={list.reload} />
      ) : !list.data ? (
        <LoadingCards />
      ) : list.data.items.length === 0 ? (
        <Card>
          {review ? (
            <EmptyState icon={<Check className="size-6" />} title="All caught up" message="Every transaction has a confirmed category." />
          ) : (
            <EmptyState
              icon={<FileUp className="size-6" />}
              title={search || activeCategory || activeAccount || start || end ? "No matches" : "No transactions yet"}
              message={search || activeCategory || activeAccount || start || end ? "Try a different search or filter." : "Import a CSV export from your bank to get started."}
              action={!(search || activeCategory || activeAccount || start || end) && <Button onClick={openImport}>Import CSV</Button>}
            />
          )}
        </Card>
      ) : (
        <Card flush>
          {groups.map(([date, items]) => (
            <section key={date} aria-label={longDate(date)}>
              <h2 className="sticky top-14 z-10 border-b border-hairline bg-surface/90 px-5 py-2 text-[13px] font-semibold text-ink-2 backdrop-blur md:top-0 sm:px-6">
                {longDate(date)}
              </h2>
              <ul>
                {items.map((t) => (
                  <li key={t.id} className="border-b border-hairline last:border-b-0">
                    <div className="flex items-center gap-3 px-5 py-3 sm:px-6">
                      <button onClick={() => setSelected(t)} className="flex min-w-0 flex-1 items-center gap-3 rounded-[10px] text-left">
                        <CategoryIcon category={t.needs_review ? null : t.category} muted={t.needs_review} />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[15px] font-medium">{t.description}</span>
                          <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-ink-2">
                            {t.needs_review ? (
                              <StatusPill status="warning" className="max-w-full truncate">
                                {t.category ? `Is it ${t.category}? · ${percent(t.confidence ?? 0)} sure` : "Needs a category"}
                              </StatusPill>
                            ) : (
                              <span>{t.category ?? "Uncategorized"}</span>
                            )}
                            <span aria-hidden className={t.needs_review ? "hidden sm:inline" : undefined}>·</span>
                            <span>{t.account_name}</span>
                          </span>
                        </span>
                        <span className={cx("tabular shrink-0 whitespace-nowrap text-[15px] font-medium", Number(t.amount) > 0 && "text-good-ink")}>
                          {cad(t.amount, { signed: true })}
                        </span>
                      </button>
                      {t.needs_review && (
                        <div className="hidden shrink-0 gap-1.5 sm:flex">
                          {t.category ? (
                            <>
                              <Button
                                size="sm"
                                variant="secondary"
                                disabled={confirming.has(t.id)}
                                onClick={() => quickConfirm(t)}
                                aria-label={`Yes, ${t.description} is ${t.category}`}
                              >
                                Yes, it's {t.category}
                              </Button>
                              <Button size="sm" variant="secondary" onClick={() => setSelected(t)}>
                                No, choose another
                              </Button>
                            </>
                          ) : (
                            <Button size="sm" variant="secondary" onClick={() => setSelected(t)}>
                              Choose a category
                            </Button>
                          )}
                        </div>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </section>
          ))}
          {list.data.total > allItems.length && (
            <div className="p-4 text-center">
              <Button variant="secondary" loading={loadingMore} onClick={loadMore}>
                Show more
              </Button>
            </div>
          )}
        </Card>
      )}

      <ImportSheet
        open={params.get("import") === "1"}
        accounts={accounts.data ?? []}
        onClose={closeImport}
        onImported={() => {
          void list.reload();
          refreshBadges();
        }}
        onReview={() => setMode("review")}
      />
      <ReceiptSheet
        open={scanning}
        accounts={accounts.data ?? []}
        categories={categories.data ?? []}
        visionEnabled={status.data?.vision?.enabled ?? true}
        onClose={() => setScanning(false)}
        onSaved={(t) => {
          setScanning(false);
          void list.reload();
          refreshBadges();
          toast(`Saved ${t.description} as ${t.category}`);
        }}
      />
      <TransactionSheet
        transaction={selected}
        categories={categories.data ?? []}
        onClose={() => setSelected(null)}
        onSaved={updated}
        onDeleted={() => {
          setSelected(null);
          void list.reload();
          refreshBadges();
          toast("Transaction deleted");
        }}
      />
    </>
  );
}
