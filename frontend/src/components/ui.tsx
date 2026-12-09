// Shared UI primitives. Every screen builds from these, so spacing, type and states stay consistent.

import { AlertTriangle, CheckCircle2, ChevronDown, Info, Loader2, OctagonAlert, RotateCw } from "lucide-react";
import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";
import { useId } from "react";

export function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

// --- layout -------------------------------------------------------------------------------

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="large-title">{title}</h1>
        {subtitle && <p className="mt-1.5 text-[15px] text-ink-2">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}

export function Card({
  children,
  className,
  title,
  subtitle,
  action,
  id,
  flush = false,
  as: Tag = "section",
}: {
  children: ReactNode;
  id?: string;
  className?: string;
  title?: ReactNode;
  subtitle?: ReactNode;
  action?: ReactNode;
  flush?: boolean;
  as?: "section" | "div" | "article";
}) {
  return (
    <Tag id={id} className={cx("min-w-0 rounded-[var(--radius-card)] bg-surface shadow-card", !flush && "p-5 sm:p-6", className)}>
      {(title || action) && (
        <div className="mb-4 flex items-start justify-between gap-3">
          <div className="min-w-0">
            {title && <h2 className="text-[17px] font-semibold tracking-tight">{title}</h2>}
            {subtitle && <p className="mt-0.5 text-[13px] text-ink-2">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </Tag>
  );
}

// --- buttons ------------------------------------------------------------------------------

type ButtonVariant = "primary" | "secondary" | "plain" | "danger";

const BUTTON_STYLES: Record<ButtonVariant, string> = {
  primary: "bg-accent text-white hover:brightness-110 active:brightness-95",
  secondary: "bg-surface-2 text-ink hover:bg-surface-3",
  plain: "text-accent-ink hover:bg-accent-soft",
  danger: "bg-critical-soft text-critical-ink hover:brightness-95",
};

export function Button({
  variant = "primary",
  size = "md",
  loading = false,
  icon,
  children,
  className,
  disabled,
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant;
  size?: "sm" | "md" | "lg";
  loading?: boolean;
  icon?: ReactNode;
}) {
  return (
    <button
      type="button"
      disabled={disabled || loading}
      className={cx(
        "inline-flex select-none items-center justify-center gap-1.5 rounded-xl font-medium transition",
        "disabled:cursor-not-allowed disabled:opacity-45",
        size === "sm" && "h-10 px-4 text-[14px]",
        size === "md" && "h-10 px-4 text-[15px]",
        size === "lg" && "h-12 px-6 text-[16px]",
        BUTTON_STYLES[variant],
        className,
      )}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
}

// --- form fields --------------------------------------------------------------------------

const FIELD_BASE =
  "min-w-0 rounded-xl border border-hairline-strong bg-surface px-3 text-[15px] text-ink outline-none transition " +
  "placeholder:text-ink-3 focus:border-accent focus:ring-4 focus:ring-accent-soft";
const FIELD = `h-10 ${FIELD_BASE}`;

export function Field({
  label,
  hint,
  error,
  children,
}: {
  label: string;
  hint?: string;
  error?: string;
  children: (id: string, describedBy: string | undefined) => ReactNode;
}) {
  const id = useId();
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-medium text-ink-2">
        {label}
      </label>
      {children(id, describedBy)}
      {error ? (
        <p id={`${id}-error`} className="text-[13px] text-critical-ink">
          {error}
        </p>
      ) : (
        hint && (
          <p id={`${id}-hint`} className="text-[13px] text-ink-3">
            {hint}
          </p>
        )
      )}
    </div>
  );
}

const hasWidth = (className?: string) => /(^|\s)w-/.test(className ?? "");

export function TextInput({ className, ...rest }: InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cx(FIELD, !hasWidth(className) && "w-full", className)} {...rest} />;
}

export function Select({
  className,
  compact = false,
  children,
  ...rest
}: SelectHTMLAttributes<HTMLSelectElement> & { compact?: boolean }) {
  return (
    <span className={cx("relative inline-flex min-w-0 max-w-full", !hasWidth(className) && "w-full")}>
      <select className={cx(FIELD_BASE, compact ? "h-9" : "h-10", "w-full appearance-none bg-none pr-9", className)} {...rest}>
        {children}
      </select>
      <ChevronDown className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-ink-3" aria-hidden />
    </span>
  );
}

export function SegmentedControl<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: { value: T; label: string }[];
  onChange: (value: T) => void;
  label: string;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-[10px] bg-surface-3/70 p-0.5">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          role="radio"
          aria-checked={value === option.value}
          onClick={() => onChange(option.value)}
          className={cx(
            "h-9 rounded-[8px] px-3.5 text-[14px] font-medium transition",
            value === option.value ? "bg-surface text-ink shadow-card" : "text-ink-2 hover:text-ink",
          )}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

// --- figures ------------------------------------------------------------------------------

export function StatTile({
  label,
  value,
  delta,
  hint,
}: {
  label: string;
  value: string;
  delta?: { text: string; good: boolean | null };
  hint?: string;
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <span className="text-[13px] font-medium text-ink-2">{label}</span>
      <span className="truncate text-[26px] font-semibold tracking-tight">{value}</span>
      {delta && (
        <span
          className={cx(
            "text-[13px] font-medium",
            delta.good === null ? "text-ink-3" : delta.good ? "text-good-ink" : "text-critical-ink",
          )}
        >
          {delta.text}
        </span>
      )}
      {hint && <span className="text-[13px] text-ink-3">{hint}</span>}
    </div>
  );
}

export type Status = "good" | "warning" | "critical" | "info";

const STATUS_STYLE: Record<Status, { pill: string; icon: ReactNode; label: string }> = {
  good: { pill: "bg-good-soft text-good-ink", icon: <CheckCircle2 className="size-3.5" aria-hidden />, label: "On track" },
  warning: {
    pill: "bg-warning-soft text-warning-ink",
    icon: <AlertTriangle className="size-3.5" aria-hidden />,
    label: "Heads up",
  },
  critical: {
    pill: "bg-critical-soft text-critical-ink",
    icon: <OctagonAlert className="size-3.5" aria-hidden />,
    label: "Over",
  },
  info: { pill: "bg-accent-soft text-accent-ink", icon: <Info className="size-3.5" aria-hidden />, label: "Note" },
};

/** A status is never colour alone: it always carries an icon and a word. */
export function StatusPill({ status, children, className }: { status: Status; children?: ReactNode; className?: string }) {
  const style = STATUS_STYLE[status];
  return (
    <span className={cx("inline-flex shrink-0 items-center gap-1 rounded-full px-2 py-0.5 text-[12px] font-medium whitespace-nowrap", style.pill, className)}>
      {style.icon}
      <span className={className?.includes("truncate") ? "truncate" : undefined}>{children ?? style.label}</span>
    </span>
  );
}

export function Pill({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1 rounded-full bg-surface-2 px-2 py-0.5 text-[12px] font-medium text-ink-2",
        className,
      )}
    >
      {children}
    </span>
  );
}

/** A meter: the fill carries severity, the track is a lighter step of the same hue. */
export function Meter({ share, status, label }: { share: number; status: Status; label: string }) {
  const fill = { good: "bg-good", warning: "bg-warning", critical: "bg-critical", info: "bg-accent" }[status];
  const track = { good: "bg-good-soft", warning: "bg-warning-soft", critical: "bg-critical-soft", info: "bg-accent-soft" }[
    status
  ];
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={Math.round(Math.min(share, 1) * 100)}
      className={cx("h-2 w-full overflow-hidden rounded-full", track)}
    >
      <div
        className={cx("chart-mark h-full rounded-full transition-[width] duration-500", fill)}
        style={{ width: `${Math.max(Math.min(share, 1) * 100, share > 0 ? 3 : 0)}%` }}
      />
    </div>
  );
}

// --- states -------------------------------------------------------------------------------

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden
      className={cx("rounded-[10px] bg-surface-2", className)}
      style={{
        backgroundImage: "linear-gradient(90deg, transparent, var(--hairline), transparent)",
        backgroundSize: "200px 100%",
        backgroundRepeat: "no-repeat",
        animation: "shimmer 1.4s ease-in-out infinite",
      }}
    />
  );
}

export function LoadingCards({ count = 3 }: { count?: number }) {
  return (
    <div role="status" aria-label="Loading" className="grid gap-4">
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className="h-28" />
      ))}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  message,
  action,
}: {
  icon: ReactNode;
  title: string;
  message: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <div className="mb-4 grid size-14 place-items-center rounded-2xl bg-accent-soft text-accent-ink">{icon}</div>
      <h3 className="text-[17px] font-semibold">{title}</h3>
      <p className="mt-1 max-w-sm text-[14px] text-ink-2">{message}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center px-6 py-10 text-center">
      <div className="mb-3 grid size-12 place-items-center rounded-2xl bg-critical-soft text-critical-ink">
        <OctagonAlert className="size-6" aria-hidden />
      </div>
      <p className="max-w-md text-[15px] font-medium">{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" className="mt-4" icon={<RotateCw className="size-3.5" />} onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

export function InlineError({ message }: { message?: string }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-[10px] bg-critical-soft px-3 py-2 text-[13px] text-critical-ink">
      {message}
    </p>
  );
}
