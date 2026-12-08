// Display formatting in Canadian English. Money stays a decimal string until it's shown.

const cadFormatter = new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD" });
const cadWhole = new Intl.NumberFormat("en-CA", { style: "currency", currency: "CAD", maximumFractionDigits: 0 });
const compactFormatter = new Intl.NumberFormat("en-CA", { notation: "compact", maximumFractionDigits: 1 });

export function toNumber(value: string | number | null | undefined): number {
  const n = typeof value === "number" ? value : Number.parseFloat(value ?? "0");
  return Number.isFinite(n) ? n : 0;
}

/** "$1,234.56"; pass `whole` to drop cents for large display figures. */
export function cad(value: string | number | null | undefined, options: { whole?: boolean; signed?: boolean } = {}) {
  const n = toNumber(value);
  const text = (options.whole ? cadWhole : cadFormatter).format(Math.abs(n));
  if (n < 0) return `−${text}`;
  return options.signed && n > 0 ? `+${text}` : text;
}

/** Axis ticks: "$900", "$1.2K". */
export function cadCompact(value: number): string {
  return Math.abs(value) < 1000 ? cadWhole.format(value) : `$${compactFormatter.format(value)}`;
}

export function percent(share: number, digits = 0): string {
  return `${(share * 100).toFixed(digits)}%`;
}

function parseDate(iso: string): Date {
  const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
  return new Date(y, (m ?? 1) - 1, d ?? 1);
}

/** "Nov 3" this year, "Nov 3, 2025" otherwise. */
export function shortDate(iso: string, today = new Date()): string {
  const date = parseDate(iso);
  const sameYear = date.getFullYear() === today.getFullYear();
  return date.toLocaleDateString("en-CA", { month: "short", day: "numeric", ...(sameYear ? {} : { year: "numeric" }) });
}

export function longDate(iso: string): string {
  return parseDate(iso).toLocaleDateString("en-CA", { month: "long", day: "numeric", year: "numeric" });
}

/** "2026-11" → "November 2026" (or "Nov" when short). */
export function monthLabel(month: string, short = false): string {
  return parseDate(`${month}-01`).toLocaleDateString("en-CA", short ? { month: "short" } : { month: "long", year: "numeric" });
}

export function daysUntil(iso: string, today = new Date()): number {
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((parseDate(iso).getTime() - start.getTime()) / 86_400_000);
}

export function greeting(name: string, now = new Date()): string {
  const hour = now.getHours();
  const part = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  return name ? `${part}, ${name}` : part;
}
