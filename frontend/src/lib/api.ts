// A small typed client for the TaxBuddy API. Errors carry the server's readable message.

import type {
  Account,
  AgentResponse,
  AgentStreamEvent,
  Alert,
  Budget,
  Dashboard,
  Goal,
  ImportReport,
  Me,
  ModelCard,
  NetWorth,
  NewTransaction,
  Paycheque,
  PaychequeSummary,
  Prediction,
  Profile,
  ReceiptDraft,
  SavingsPlan,
  SystemStatus,
  TaxSource,
  Transaction,
  TransactionPage,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "/api";

/** Fired on `window` when the server answers 401 outside `/auth`: the session ended, so the
 * app goes back to the sign-in screen. */
export const SIGNED_OUT_EVENT = "taxbuddy:signed-out";

function noticeSignedOut(path: string, status: number) {
  if (status === 401 && !path.startsWith("/auth/")) window.dispatchEvent(new Event(SIGNED_OUT_EVENT));
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

const HUMAN_VALIDATION: [RegExp, string][] = [
  [/^Input should be greater than 0$/i, "must be greater than 0"],
  [/^Input should be greater than or equal to 0$/i, "cannot be negative"],
  [/^Input should be a valid decimal$/i, "enter a valid amount"],
  [/^Decimal input should have no more than (\d+) digits in total$/i, "amount is too large (max $1 digits)"],
  [/^Decimal input should have no more than \d+ digits before the decimal point$/i, "amount is too large"],
  [/^Decimal input should have no more than 2 decimal places$/i, "use up to two decimal places"],
];

function humanizeValidation(msg: string): string {
  const cleaned = msg.replace(/^Value error, /, "");
  for (const [pattern, replacement] of HUMAN_VALIDATION) {
    if (pattern.test(cleaned)) return cleaned.replace(pattern, replacement);
  }
  return cleaned;
}

/** Turn FastAPI's error body (a string, or a list of field errors) into one sentence. */
export function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return capitalize(detail);
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d: { loc?: (string | number)[]; msg?: string }) => {
        const parts = (d.loc ?? []).filter((p) => p !== "body");
        const rowIndex = parts.find((p): p is number => typeof p === "number");
        const field = parts
          .filter((p): p is string => typeof p === "string")
          .map((p) => p.replaceAll("_", " "))
          .join(" ");
        const msg = humanizeValidation(d.msg ?? "is invalid");
        const prefix = field
          ? `${capitalize(field)}${rowIndex !== undefined ? ` (row ${rowIndex + 1})` : ""}`
          : rowIndex !== undefined
            ? `Row ${rowIndex + 1}`
            : "";
        return prefix ? `${prefix}: ${msg}` : capitalize(msg);
      })
      .join(". ");
  }
  if (status === 0) return "Can't reach TaxBuddy's server. Is it running (./scripts/dev)?";
  return `Something went wrong (error ${status}).`;
}

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, {
      credentials: "include",
      ...init,
      headers: init.body instanceof FormData ? init.headers : { "Content-Type": "application/json", ...init.headers },
    });
  } catch {
    throw new ApiError(errorMessage(null, 0), 0);
  }
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    noticeSignedOut(path, response.status);
    throw new ApiError(errorMessage(body, response.status), response.status);
  }
  return body as T;
}

const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return entries.length ? `?${new URLSearchParams(entries.map(([k, v]) => [k, String(v)]))}` : "";
}

export interface TransactionFilters {
  start?: string;
  end?: string;
  category?: string;
  account_id?: number;
  needs_review?: boolean;
  q?: string;
  limit?: number;
  offset?: number;
}

export const api = {
  me: () => request<Me>("/auth/me"),
  signIn: (email: string, password: string) => request<Me>("/auth/login", json("POST", { email, password })),
  signUp: (email: string, password: string) => request<Me>("/auth/register", json("POST", { email, password })),
  signOut: () => request<void>("/auth/logout", { method: "POST" }),

  profile: () => request<Profile>("/profile"),
  updateProfile: (patch: Partial<Profile>) => request<Profile>("/profile", json("PATCH", patch)),

  dashboard: (month?: string) => request<Dashboard>(`/dashboard${query({ month })}`),
  seedDemo: () => request<ImportReport>("/demo/seed", { method: "POST" }),
  resetDemo: () => request<void>("/demo/reset", { method: "POST" }),

  accounts: () => request<Account[]>("/accounts"),
  netWorth: () => request<NetWorth>("/accounts/net-worth"),
  createAccount: (body: Partial<Account>) => request<Account>("/accounts", json("POST", body)),
  updateAccount: (id: number, body: Partial<Account>) => request<Account>(`/accounts/${id}`, json("PATCH", body)),
  deleteAccount: (id: number) => request<void>(`/accounts/${id}`, { method: "DELETE" }),

  transactions: (filters: TransactionFilters = {}) =>
    request<TransactionPage>(`/transactions${query({ ...filters })}`),
  categories: () => request<string[]>("/categories"),
  setCategory: (id: number, category: string) =>
    request<Transaction>(`/transactions/${id}`, json("PATCH", { category })),
  deleteTransaction: (id: number) => request<void>(`/transactions/${id}`, { method: "DELETE" }),
  addTransaction: (body: NewTransaction) => request<Transaction>("/transactions", json("POST", body)),
  scanReceipt: (photo: File) => {
    const form = new FormData();
    form.append("file", photo);
    return request<ReceiptDraft>("/transactions/receipt", { method: "POST", body: form });
  },
  importCsv: (file: File, accountId: number) => {
    const form = new FormData();
    form.append("file", file);
    form.append("account_id", String(accountId));
    return request<ImportReport>("/transactions/import", { method: "POST", body: form });
  },

  paycheques: () => request<Paycheque[]>("/paycheques"),
  paychequeSummary: (year?: number) => request<PaychequeSummary>(`/paycheques/summary${query({ year })}`),
  createPaycheque: (body: Record<string, string>) => request<Paycheque>("/paycheques", json("POST", body)),
  deletePaycheque: (id: number) => request<void>(`/paycheques/${id}`, { method: "DELETE" }),

  goals: () => request<Goal[]>("/goals"),
  createGoal: (body: Record<string, string | null>) => request<Goal>("/goals", json("POST", body)),
  updateGoal: (id: number, body: Record<string, string | null>) => request<Goal>(`/goals/${id}`, json("PATCH", body)),
  deleteGoal: (id: number) => request<void>(`/goals/${id}`, { method: "DELETE" }),
  budgets: () => request<Budget[]>("/budgets"),
  saveBudgets: (body: { category: string; monthly_limit: string }[]) =>
    request<Budget[]>("/budgets", json("PUT", body)),
  savings: () => request<SavingsPlan>("/analytics/savings"),

  alerts: () => request<Alert[]>("/alerts"),
  markAlert: (id: number, read: boolean) => request<Alert>(`/alerts/${id}`, json("PATCH", { read })),
  runAlerts: () => request<Alert[]>("/alerts/run", { method: "POST" }),

  ask: (question: string, history: { question: string; answer: string }[] = []) => request<AgentResponse>("/agent/ask", json("POST", { question, history })),
  askStream: async (question: string, onEvent: (event: AgentStreamEvent) => void, history: { question: string; answer: string }[] = []): Promise<AgentResponse> => {
    let response: Response;
    try {
      response = await fetch(`${BASE}/agent/ask/stream`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, history }),
      });
    } catch {
      throw new ApiError(errorMessage(null, 0), 0);
    }
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      noticeSignedOut("/agent/ask/stream", response.status);
      throw new ApiError(errorMessage(body, response.status), response.status);
    }
    if (!response.body) return api.ask(question, history);

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalResponse: AgentResponse | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        for (const line of frame.split("\n")) {
          if (!line.startsWith("data:")) continue;
          const raw = line.slice(5).trim();
          if (!raw) continue;
          const event = JSON.parse(raw) as AgentStreamEvent;
          onEvent(event);
          if (event.type === "done") finalResponse = event.response;
        }
      }
    }
    if (!finalResponse) throw new ApiError("The assistant stopped before finishing its reply.", 500);
    return finalResponse;
  },
  taxSources: () => request<TaxSource[]>("/tax/sources"),

  predict: (description: string, amount: string) =>
    request<Prediction>("/ml/predict", json("POST", { description, amount })),
  modelCard: () => request<ModelCard>("/ml/model"),
  confusionMatrixUrl: `${BASE}/ml/confusion-matrix.png`,
  status: () => request<SystemStatus>("/status"),
};
