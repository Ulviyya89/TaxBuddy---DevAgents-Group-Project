import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ASK_THREAD_KEY, TAX_THREAD_KEY } from "../ask/AskBuddyPage";
import { AuthPage } from "./AuthPage";

afterEach(() => {
  vi.unstubAllGlobals();
  sessionStorage.clear();
});

const ME = { email: "alex@example.com", profile: { display_name: "", province: "ON", onboarded: false } };

function renderAt(path: "/login" | "/signup") {
  const router = createMemoryRouter(
    [
      { path: "/login", element: <AuthPage mode="signin" /> },
      { path: "/signup", element: <AuthPage mode="signup" /> },
      { path: "/", element: <p>Overview</p> },
      { path: "/welcome", element: <p>Onboarding</p> },
    ],
    { initialEntries: [path] },
  );
  render(<RouterProvider router={router} />);
}

async function fillAndSubmit(button: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Email"), "alex@example.com");
  await user.type(screen.getByLabelText("Password"), "correct horse battery");
  await user.click(screen.getByRole("button", { name: button }));
}

describe("AuthPage", () => {
  it("signs in and goes to the app", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(ME)));
    vi.stubGlobal("fetch", fetchMock);
    renderAt("/login");

    await fillAndSubmit("Sign in");

    expect(await screen.findByText("Overview")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/auth/login");
    expect(JSON.parse(init.body)).toEqual({ email: "alex@example.com", password: "correct horse battery" });
  });

  it("shows the server's message and stays on the form when sign-in fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Email or password is incorrect." }), { status: 401 })),
    );
    renderAt("/login");

    await fillAndSubmit("Sign in");

    expect(await screen.findByText("Email or password is incorrect.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });

  it("creates an account and continues to onboarding", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify(ME), { status: 201 }));
    vi.stubGlobal("fetch", fetchMock);
    renderAt("/signup");

    expect(screen.getByText("At least 8 characters.")).toBeInTheDocument();
    await fillAndSubmit("Create account");

    expect(await screen.findByText("Onboarding")).toBeInTheDocument();
    expect(fetchMock.mock.calls[0][0]).toBe("/api/auth/register");
  });

  it("links between signing in and creating an account", async () => {
    renderAt("/login");
    await userEvent.setup().click(screen.getByRole("link", { name: "Create an account" }));
    expect(await screen.findByRole("heading", { name: "Create your account" })).toBeInTheDocument();
  });

  it("clears stale auth errors when editing inputs or switching modes, and clears stored chats on sign-in", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ detail: "Email or password is incorrect." }), { status: 401 }))
      .mockResolvedValueOnce(new Response(JSON.stringify(ME)));
    vi.stubGlobal("fetch", fetchMock);
    sessionStorage.setItem(ASK_THREAD_KEY, JSON.stringify([{ question: "prev user question" }]));
    sessionStorage.setItem(TAX_THREAD_KEY, JSON.stringify([{ question: "prev tax question" }]));
    renderAt("/login");

    await fillAndSubmit("Sign in");
    expect(await screen.findByText("Email or password is incorrect.")).toBeInTheDocument();

    // Switching to /signup clears the error.
    await userEvent.setup().click(screen.getByRole("link", { name: "Create an account" }));
    expect(screen.queryByText("Email or password is incorrect.")).not.toBeInTheDocument();

    // Switching back and signing in clears stored chats from any prior user.
    await userEvent.setup().click(screen.getByRole("link", { name: "Sign in" }));
    await userEvent.setup().type(screen.getByLabelText("Password"), "correct horse battery");
    await userEvent.setup().click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Overview")).toBeInTheDocument();
    expect(sessionStorage.getItem(ASK_THREAD_KEY)).toBeNull();
    expect(sessionStorage.getItem(TAX_THREAD_KEY)).toBeNull();
  });
});
