// Routes and two gates: without a session every route leads to /login, and until the
// profile is onboarded every route leads to /welcome.

import type { ReactNode } from "react";
import { Component, lazy, Suspense, useCallback, useEffect, useState } from "react";
import { createBrowserRouter, Navigate, Outlet, RouterProvider, useLocation, useNavigate } from "react-router";

import { AppShell } from "./components/AppShell";
import { ToastProvider } from "./components/Toast";
import { Button, ErrorState, LoadingCards } from "./components/ui";
import { ApiError, api, SIGNED_OUT_EVENT } from "./lib/api";
import { clearStoredConversations, ShellProvider, useShell } from "./lib/shell";
import type { Me } from "./lib/types";
import { Dashboard } from "./pages/Dashboard";
import { AuthPage } from "./pages/auth/AuthPage";
import { Onboarding } from "./pages/Onboarding";

const Transactions = lazy(() => import("./pages/transactions/TransactionsPage"));
const Accounts = lazy(() => import("./pages/accounts/AccountsPage"));
const Paycheques = lazy(() => import("./pages/paycheques/PaychequesPage"));
const Savings = lazy(() => import("./pages/savings/SavingsPage"));
const AskBuddy = lazy(() => import("./pages/ask/AskBuddyPage"));
const TaxCentre = lazy(() => import("./pages/tax/TaxCentrePage"));
const Settings = lazy(() => import("./pages/Settings"));

function ProfileGate({ children }: { children: ReactNode }) {
  const location = useLocation();
  const [me, setMe] = useState<Me>();
  const [status, setStatus] = useState<"loading" | "ready" | "signed-out" | "error">("loading");
  const [error, setError] = useState<string>();

  const load = useCallback(async () => {
    setStatus("loading");
    try {
      setMe(await api.me());
      setStatus("ready");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setStatus("signed-out");
      } else {
        setError(err instanceof Error ? err.message : String(err));
        setStatus("error");
      }
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  useEffect(() => {
    // Any 401 inside the app means the session ended: wipe stored chats and go back to sign in.
    const onSignedOut = () => {
      clearStoredConversations();
      setStatus("signed-out");
    };
    window.addEventListener(SIGNED_OUT_EVENT, onSignedOut);
    return () => window.removeEventListener(SIGNED_OUT_EVENT, onSignedOut);
  }, []);

  if (status === "signed-out") {
    return <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}${location.hash}` }} />;
  }
  if (status === "loading" && !me) {
    return (
      <div className="mx-auto max-w-3xl p-10">
        <LoadingCards />
      </div>
    );
  }
  if (!me) {
    return (
      <div className="grid min-h-dvh place-items-center p-6">
        <ErrorState message={error ?? "Couldn't load your profile."} onRetry={load} />
      </div>
    );
  }
  return (
    <ShellProvider email={me.email} profile={me.profile} setProfile={(profile) => setMe({ ...me, profile })}>
      {children}
    </ShellProvider>
  );
}

function Shell() {
  const { badges } = useShell();
  return <AppShell badges={badges} />;
}

function NotFound() {
  const navigate = useNavigate();
  return (
    <div className="grid min-h-[60dvh] place-items-center text-center">
      <div>
        <p className="eyebrow">404</p>
        <h1 className="large-title mt-2">This page doesn't exist</h1>
        <Button className="mt-6" onClick={() => navigate("/")}>
          Back to Overview
        </Button>
      </div>
    </div>
  );
}

class AppErrorBoundary extends Component<{ children: ReactNode }, { hasError: boolean }> {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="grid min-h-dvh place-items-center p-6">
          <ErrorState
            message="Something went wrong rendering this screen. Reload to try again."
            onRetry={() => window.location.reload()}
          />
        </div>
      );
    }
    return this.props.children;
  }
}

function RouteError() {
  return (
    <div className="grid min-h-dvh place-items-center p-6">
      <ErrorState
        message="Something went wrong loading this page. Reload to try again."
        onRetry={() => window.location.reload()}
      />
    </div>
  );
}

const page = (element: ReactNode) => <Suspense fallback={<LoadingCards />}>{element}</Suspense>;

const router = createBrowserRouter([
  { path: "/login", element: <AuthPage key="signin" mode="signin" />, errorElement: <RouteError /> },
  { path: "/signup", element: <AuthPage key="signup" mode="signup" />, errorElement: <RouteError /> },
  {
    errorElement: <RouteError />,
    element: (
      <ProfileGate>
        <Outlet />
      </ProfileGate>
    ),
    children: [
      { path: "/welcome", element: <OnboardingRoute /> },
      {
        element: <RequireOnboarded />,
        children: [
          {
            element: <Shell />,
            children: [
              { index: true, element: <Dashboard /> },
              { path: "transactions", element: page(<Transactions />) },
              { path: "accounts", element: page(<Accounts />) },
              { path: "paycheques", element: page(<Paycheques />) },
              { path: "savings", element: page(<Savings />) },
              { path: "ask", element: page(<AskBuddy />) },
              { path: "tax", element: page(<TaxCentre />) },
              { path: "settings", element: page(<Settings />) },
              { path: "*", element: <NotFound /> },
            ],
          },
        ],
      },
    ],
  },
]);

function RequireOnboarded() {
  const { profile } = useShell();
  return profile.onboarded ? <Outlet /> : <Navigate to="/welcome" replace />;
}

function OnboardingRoute() {
  const { profile } = useShell();
  // Capture initial status so finishing onboarding doesn't race Onboarding's own
  // navigate("/transactions?import=1") and override it with "/".
  const [alreadyOnboarded] = useState(profile.onboarded);
  return alreadyOnboarded ? <Navigate to="/" replace /> : <Onboarding />;
}

export function App() {
  return (
    <AppErrorBoundary>
      <ToastProvider>
        <RouterProvider router={router} />
      </ToastProvider>
    </AppErrorBoundary>
  );
}
