import {
  ArrowLeftRight,
  BookOpen,
  Bus,
  CircleDollarSign,
  Clapperboard,
  HeartPulse,
  Home,
  Lightbulb,
  Receipt,
  Repeat,
  ShoppingBag,
  ShoppingCart,
  Smartphone,
  User,
  Utensils,
  HelpCircle,
} from "lucide-react";
import type { ReactNode } from "react";

const ICONS: Record<string, ReactNode> = {
  Groceries: <ShoppingCart />,
  Dining: <Utensils />,
  Transport: <Bus />,
  Housing: <Home />,
  Utilities: <Lightbulb />,
  Phone: <Smartphone />,
  Subscriptions: <Repeat />,
  Shopping: <ShoppingBag />,
  Entertainment: <Clapperboard />,
  Health: <HeartPulse />,
  Education: <BookOpen />,
  Personal: <User />,
  Fees: <Receipt />,
  Income: <CircleDollarSign />,
  Transfer: <ArrowLeftRight />,
};

export function CategoryIcon({ category, muted = false }: { category: string | null; muted?: boolean }) {
  return (
    <span
      aria-hidden
      className={`grid size-10 shrink-0 place-items-center rounded-full [&>svg]:size-[18px] ${
        muted ? "bg-surface-2 text-ink-3" : category === "Income" ? "bg-good-soft text-good-ink" : "bg-accent-soft text-accent-ink"
      }`}
    >
      {(category && ICONS[category]) ?? <HelpCircle />}
    </span>
  );
}
