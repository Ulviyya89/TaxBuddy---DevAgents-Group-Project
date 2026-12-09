// The frame around every screen: sidebar navigation (a drawer on small screens) and the page.

import {
  ArrowLeftRight,
  GraduationCap,
  LayoutGrid,
  Menu,
  MessageCircle,
  PiggyBank,
  Receipt,
  Settings,
  Wallet,
  X,
} from "lucide-react";
import type { ReactNode } from "react";
import { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router";

import { cx } from "./ui";

interface NavItem {
  to: string;
  label: string;
  icon: ReactNode;
}

const GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: "Money",
    items: [
      { to: "/", label: "Overview", icon: <LayoutGrid className="size-[18px]" /> },
      { to: "/transactions", label: "Transactions", icon: <ArrowLeftRight className="size-[18px]" /> },
      { to: "/accounts", label: "Accounts", icon: <Wallet className="size-[18px]" /> },
      { to: "/paycheques", label: "Paycheques", icon: <Receipt className="size-[18px]" /> },
      { to: "/savings", label: "Savings & goals", icon: <PiggyBank className="size-[18px]" /> },
    ],
  },
  {
    label: "Ask & learn",
    items: [
      { to: "/ask", label: "Ask Buddy", icon: <MessageCircle className="size-[18px]" /> },
      { to: "/tax", label: "Tax Learning Centre", icon: <GraduationCap className="size-[18px]" /> },
    ],
  },
];

function Logo() {
  return (
    <div className="flex items-center gap-3 px-3">
      <img src="/favicon.svg" alt="" className="size-11 rounded-[12px]" />
      <div className="leading-tight">
        <div className="text-[19px] font-bold tracking-tight">TaxBuddy</div>
        <div className="text-[12px] text-ink-3">Your financial companion.</div>
      </div>
    </div>
  );
}

function NavLinks({ badges, onNavigate }: { badges: Record<string, number>; onNavigate?: () => void }) {
  const link = (item: NavItem) => (
    <NavLink
      key={item.to}
      to={item.to}
      end={item.to === "/"}
      onClick={onNavigate}
      className={({ isActive }) =>
        cx(
          "flex h-11 items-center gap-3 rounded-xl px-3 text-[14px] font-medium transition-colors",
          isActive ? "bg-surface-3 text-ink font-semibold" : "text-ink hover:bg-surface-3/60",
        )
      }
    >
      {({ isActive }) => (
        <>
          <span className={isActive ? "text-accent-ink" : "text-ink-2"}>{item.icon}</span>
          <span className="flex-1 truncate">{item.label}</span>
          {badges[item.to] ? (
            <span
              className={cx(
                "min-w-5 rounded-full px-1.5 text-center text-[12px] font-semibold leading-5",
                isActive ? "bg-surface text-accent-ink" : "bg-critical-soft text-critical-ink",
              )}
              aria-label={`${badges[item.to]} new`}
            >
              {badges[item.to]}
            </span>
          ) : null}
        </>
      )}
    </NavLink>
  );

  return (
    <nav aria-label="Main" className="flex flex-1 flex-col gap-6">
      {GROUPS.map((group) => (
        <div key={group.label} className="flex flex-col gap-0.5">
          <div className="eyebrow mb-1 px-3">{group.label}</div>
          {group.items.map(link)}
        </div>
      ))}
      <div className="mt-auto">{link({ to: "/settings", label: "Settings", icon: <Settings className="size-[18px]" /> })}</div>
    </nav>
  );
}

export function AppShell({ badges }: { badges: Record<string, number> }) {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const menuBtnRef = useRef<HTMLButtonElement>(null);
  const closeBtnRef = useRef<HTMLButtonElement>(null);
  const drawerRef = useRef<HTMLDivElement>(null);

  const closeDrawer = useCallback(() => {
    setOpen(false);
    requestAnimationFrame(() => menuBtnRef.current?.focus());
  }, []);

  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  useEffect(() => {
    if (!open) return;
    closeBtnRef.current?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        closeDrawer();
        return;
      }
      if (event.key !== "Tab" || !drawerRef.current) return;
      const focusable = drawerRef.current.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, closeDrawer]);

  return (
    <div className="min-h-dvh md:pl-[240px]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:bg-surface focus:px-4 focus:py-2"
      >
        Skip to content
      </a>

      <aside className="fixed inset-y-0 left-0 hidden overflow-y-auto w-[240px] flex-col gap-8 border-r border-hairline bg-surface-2 px-3 pt-7 pb-5 backdrop-blur-2xl backdrop-saturate-150 md:flex">
        <Logo />
        <NavLinks badges={badges} />
      </aside>

      <div className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-hairline bg-material px-4 backdrop-blur-2xl md:hidden">
        <Logo />
        <button
          ref={menuBtnRef}
          onClick={() => setOpen(true)}
          aria-label="Open menu"
          aria-expanded={open}
          className="grid size-9 place-items-center rounded-full hover:bg-surface-3/60"
        >
          <Menu className="size-5" aria-hidden />
        </button>
      </div>

      {open && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <div aria-hidden className="absolute inset-0 bg-black/30 backdrop-blur-sm" onClick={closeDrawer} />
          <div
            ref={drawerRef}
            className="enter absolute inset-y-0 left-0 flex w-[280px] flex-col gap-6 bg-surface px-3 pt-5 pb-4 shadow-lift"
          >
            <div className="flex items-center justify-between pr-1">
              <Logo />
              <button
                ref={closeBtnRef}
                onClick={closeDrawer}
                aria-label="Close menu"
                className="grid size-10 place-items-center rounded-full bg-surface-2"
              >
                <X className="size-4" aria-hidden />
              </button>
            </div>
            <NavLinks badges={badges} onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <main id="main" tabIndex={-1} key={location.pathname} className="enter mx-auto w-full min-w-0 max-w-[1440px] px-4 pt-8 pb-20 outline-none sm:px-8 md:pt-8">
        <Outlet />
      </main>
    </div>
  );
}
