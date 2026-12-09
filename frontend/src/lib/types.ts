// Shapes returned by the FastAPI backend. Money arrives as a decimal string ("50.00").

export type Money = string;

export interface Profile {
  display_name: string;
  province: string;
  onboarded: boolean;
}

/** The signed-in user (`GET /auth/me`). */
export interface Me {
  email: string;
  profile: Profile;
}

export type AccountKind = "chequing" | "savings" | "gic" | "credit";

export interface Account {
  id: number;
  name: string;
  kind: AccountKind;
  institution: string;
  balance: Money;
  interest_rate: number | null;
  maturity_date: string | null;
}

export interface NetWorth {
  net_worth: Money;
  accounts: number;
}

export interface Transaction {
  id: number;
  account_id: number;
  account_name: string;
  date: string;
  description: string;
  amount: Money;
  category: string | null;
  category_source: "import" | "model" | "user";
  confidence: number | null;
  needs_review: boolean;
}

export interface TransactionPage {
  items: Transaction[];
  total: number;
}

export interface ReceiptDraft {
  date: string | null;
  description: string | null;
  amount: Money;
  category: string | null;
  confidence: number | null;
  needs_review: boolean;
  model: string;
}

export interface NewTransaction {
  account_id: number;
  date: string;
  description: string;
  amount: Money;
  category: string;
}

export interface ImportReport {
  batch_id: number;
  filename: string;
  rows_total: number;
  imported: number;
  duplicates: number;
  needs_review: number;
  errors: { line: number; message: string }[];
  date_format: string;
  columns: Record<string, string>;
}

export interface Paycheque {
  id: number;
  employer: string;
  pay_date: string;
  gross: Money;
  income_tax: Money;
  cpp: Money;
  ei: Money;
  other_deductions: Money;
  net: Money;
}

export interface PaychequeSummary {
  year: number;
  count: number;
  gross: Money;
  net: Money;
  deductions: { name: string; amount: Money; share_of_gross: number }[];
  take_home_share: number;
}

export interface Goal {
  id: number;
  name: string;
  target_amount: Money;
  saved_amount: Money;
  target_date: string | null;
  progress: number;
  remaining: Money;
  months_left: number | null;
  monthly_needed: Money | null;
}

export interface Budget {
  category: string;
  monthly_limit: Money;
  spent_this_month: Money;
  share_used: number;
}

export interface Alert {
  id: number;
  kind: "budget" | "subscription" | "gic_maturity";
  severity: "info" | "warning" | "critical";
  title: string;
  message: string;
  due_date: string | null;
  read_at: string | null;
  created_at: string;
}

export interface CategoryTotal {
  category: string;
  amount: Money;
  count: number;
}

export interface PeriodSummary {
  start: string | null;
  end: string | null;
  income: Money;
  spending: Money;
  surplus: Money;
  spending_by_category: CategoryTotal[];
  transaction_count: number;
  transfers_excluded: number;
}

export interface MonthTotal {
  month: string;
  income: Money;
  spending: Money;
  surplus: Money;
}

export interface RecurringPayment {
  merchant: string;
  cadence: string;
  typical_amount: Money;
  monthly_cost: Money;
  occurrences: number;
  last_date: string;
  next_expected_date: string;
  category: string;
}

export interface Dashboard {
  profile: { display_name: string; onboarded: boolean };
  month: string;
  months_available: string[];
  is_current_month: boolean;
  balances: {
    net_worth: Money;
    by_kind: Partial<Record<AccountKind, Money>>;
    accounts: { id: number; name: string; kind: AccountKind; balance: Money; maturity_date: string | null }[];
  };
  summary: PeriodSummary;
  previous: PeriodSummary;
  trend: MonthTotal[];
  alerts: { unread: number; items: Alert[] };
  goals: Goal[];
  budgets: Budget[];
  review_count: number;
  recurring: RecurringPayment[];
}

export interface SavingsSuggestion {
  kind: "reduce_category" | "review_subscription" | "save_surplus" | "deficit_warning";
  title: string;
  monthly_amount: Money;
  detail: string;
}

export interface SavingsPlan {
  start: string;
  end: string;
  months: number;
  average_monthly_income: Money;
  average_monthly_spending: Money;
  average_monthly_surplus: Money;
  potential_monthly_savings: Money;
  suggestions: SavingsSuggestion[];
}

export interface SourceRef {
  title: string;
  url: string;
  heading: string;
  snippet: string;
  score: number;
}

export interface AgentResponse {
  question: string;
  status: "answered" | "no_match" | "error";
  answer: string;
  tool: { name: string; reason: string; arguments: Record<string, unknown> } | null;
  data: Record<string, unknown> | null;
  sources: SourceRef[];
  explanation_source: "llm" | "template" | "none";
  prompt_version: string;
  disclaimer: string | null;
}

export interface Prediction {
  category: string;
  confidence: number;
  needs_review: boolean;
  threshold: number;
  top_words: { word: string; weight: number }[];
  alternatives: { category: string; confidence: number }[];
}

export interface TaxSource {
  id: string;
  title: string;
  url: string;
  publisher: string;
  sections: number;
}

export type AgentStreamEvent =
  | { type: "status"; stage: "routing" }
  | { type: "routed"; tool: NonNullable<AgentResponse["tool"]>; prompt_version: string }
  | { type: "tool_result"; data: Record<string, unknown> | null; sources: SourceRef[]; no_match: boolean }
  | { type: "done"; response: AgentResponse };

export interface SystemStatus {
  database: string;
  llm: { model: string; reachable: boolean };
  vision?: { model: string | null; enabled: boolean };
  router_prompt: string;
  retrieval: { embedder: string; vector_store: string; min_score: number };
  classifier: { model: string; threshold: number; trained_at: string } | null;
  questions_answered: number;
}

export interface ModelCard {
  model: string;
  threshold: number;
  target_precision: number;
  trained_at: string;
  test: Record<string, number>;
  baseline_test: Record<string, number>;
  train_fit: Record<string, number>;
  unseen_merchants: { model: Record<string, number>; baseline: Record<string, number>; rows: number };
  top_confusions: { true: string; predicted: string; count: number }[];
  per_class_f1: Record<string, number>;
  examples: {
    case: string;
    description: string;
    amount: number;
    true: string;
    predicted: string;
    confidence: number;
    top_words: { word: string; weight: number }[];
  }[];
}
