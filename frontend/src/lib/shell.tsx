// App-wide state the pages share: who is signed in, their profile and the sidebar badges.

import type { ReactNode } from "react";
import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { api } from "./api";
import type { Profile } from "./types";

export const ASK_THREAD_KEY = "taxbuddy-ask-thread";
export const TAX_THREAD_KEY = "taxbuddy-tax-thread";

export function clearStoredConversations() {
  try {
    sessionStorage.removeItem(ASK_THREAD_KEY);
    sessionStorage.removeItem(TAX_THREAD_KEY);
  } catch {
    // Ignore storage access errors in restricted environments.
  }
}

interface ShellState {
  email: string;
  profile: Profile;
  setProfile: (profile: Profile) => void;
  badges: Record<string, number>;
  refreshBadges: () => void;
  adjustBadge: (path: string, delta: number) => void;
}

const ShellContext = createContext<ShellState | null>(null);

export function useShell(): ShellState {
  const value = useContext(ShellContext);
  if (!value) throw new Error("useShell must be used inside ShellProvider");
  return value;
}

export function useOptionalShell(): ShellState | null {
  return useContext(ShellContext);
}

export function ShellProvider({
  email,
  profile,
  setProfile,
  children,
}: {
  email: string;
  profile: Profile;
  setProfile: (p: Profile) => void;
  children: ReactNode;
}) {
  const [badges, setBadges] = useState<Record<string, number>>({});
  const refreshBadges = useCallback(() => {
    Promise.all([api.alerts(), api.transactions({ needs_review: true, limit: 1 })])
      .then(([alerts, review]) =>
        setBadges({ "/": alerts.filter((a) => !a.read_at).length, "/transactions": review.total }),
      )
      .catch(() => setBadges({}));
  }, []);
  const adjustBadge = useCallback((path: string, delta: number) => {
    setBadges((prev) => ({ ...prev, [path]: Math.max(0, (prev[path] ?? 0) + delta) }));
  }, []);
  useEffect(refreshBadges, [refreshBadges]);
  return (
    <ShellContext.Provider value={{ email, profile, setProfile, badges, refreshBadges, adjustBadge }}>
      {children}
    </ShellContext.Provider>
  );
}
