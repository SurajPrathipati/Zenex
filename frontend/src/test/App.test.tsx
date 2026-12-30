import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "@/App";

describe("Zenex 2.0 App", () => {
  beforeEach(() => {
    window.localStorage.clear();
    window.history.pushState({}, "", "/");
    document.documentElement.classList.remove("dark");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me") || url.includes("/api/v1/auth/refresh")) {
          return Promise.resolve({
            ok: false,
            status: 401,
            json: async () => ({ error: { code: "auth_required", message: "Authentication required." } }),
          });
        }
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            name: "Zenex 2.0",
            tagline: "Learn Together. Grow Together.",
            version: "0.2.0",
            environment: "test",
            api_prefix: "/api/v1",
            architecture: "modular-monolith",
            active_phase: "Phase 02",
          }),
        });
      }),
    );
  });

  it("renders the overview shell and toggles light/dark theme", async () => {
    render(<App />);
    expect(screen.getByRole("heading", { name: /learn together\./i })).toBeInTheDocument();
    expect(await screen.findByText(/API v0\.2\.0 connected/i)).toBeInTheDocument();

    const toggle = screen.getByRole("button", { name: /switch to (dark|light) mode/i });
    const hadDark = document.documentElement.classList.contains("dark");
    fireEvent.click(toggle);
    expect(document.documentElement.classList.contains("dark")).toBe(!hadDark);
  });

  it("navigates to the design system page", async () => {
    render(<App />);
    const nav = screen.getByRole("navigation", { name: /primary navigation/i });
    fireEvent.click(within(nav).getByRole("link", { name: /design system/i }));
    expect(await screen.findByRole("heading", { name: /design system/i })).toBeInTheDocument();
    expect(screen.getByText(/Color Tokens/i)).toBeInTheDocument();
  });

  it("navigates to sign in page from header", async () => {
    render(<App />);
    const signInLinks = await screen.findAllByRole("link", { name: /sign in/i });
    fireEvent.click(signInLinks[0]);
    expect(await screen.findByRole("heading", { name: /sign in to zenex/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/email or username/i)).toBeInTheDocument();
  });

  it("hides Sign Out in mobile drawer when unauthenticated", async () => {
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /open navigation menu/i }));
    const drawer = await screen.findByLabelText("Mobile navigation");
    expect(within(drawer).queryByRole("button", { name: /sign out/i })).not.toBeInTheDocument();
  });

  it("shows Sign Out in mobile drawer when authenticated, logs out, closes drawer, and navigates to /login", async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/v1/auth/me")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            id: "u-1",
            email: "alice@zenex.dev",
            username: "alice",
            role: "learner",
            status: "active",
            is_email_verified: true,
            email_verified_at: "2026-12-01T00:00:00Z",
            last_login_at: "2026-12-29T00:00:00Z",
            created_at: "2026-12-01T00:00:00Z",
            profile: {
              id: "p-1",
              user_id: "u-1",
              display_name: "Alice Learner",
              bio: null,
              branch: "CSE",
              institution: null,
              learning_goals: null,
              avatar_url: null,
              privacy_profile_visibility: "members",
              privacy_show_email: false,
              privacy_show_activity: true,
              updated_at: "2026-12-01T00:00:00Z",
            },
          }),
        });
      }
      if (url.includes("/api/v1/auth/logout")) {
        expect(init?.method).toBe("POST");
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({ message: "Signed out successfully." }),
        });
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        json: async () => ({
          name: "Zenex 2.0",
          tagline: "Learn Together. Grow Together.",
          version: "0.2.0",
          environment: "test",
          api_prefix: "/api/v1",
          architecture: "modular-monolith",
          active_phase: "Phase 08",
        }),
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);
    await screen.findAllByText("Alice Learner");

    fireEvent.click(screen.getByRole("button", { name: /open navigation menu/i }));
    const drawer = await screen.findByLabelText("Mobile navigation");
    const signOutBtn = within(drawer).getByRole("button", { name: /sign out/i });
    fireEvent.click(signOutBtn);

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/auth/logout"),
        expect.objectContaining({ method: "POST" }),
      );
    });
    expect(await screen.findByRole("heading", { name: /sign in to zenex/i })).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByLabelText("Mobile navigation")).not.toBeInTheDocument();
    });
    expect(window.location.pathname).toBe("/login");
  });

  it("keeps desktop Settings link scrollable and Sign Out pinned in sidebar when authenticated", async () => {
    const fetchMock = vi.fn().mockImplementation((input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.includes("/api/v1/auth/me")) {
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({
            id: "u-1",
            email: "alice@zenex.dev",
            username: "alice",
            role: "learner",
            status: "active",
            is_email_verified: true,
            email_verified_at: "2026-12-01T00:00:00Z",
            last_login_at: "2026-12-29T00:00:00Z",
            created_at: "2026-12-01T00:00:00Z",
            profile: {
              id: "p-1",
              user_id: "u-1",
              display_name: "Alice Learner",
              bio: null,
              branch: "CSE",
              institution: null,
              learning_goals: null,
              avatar_url: null,
              privacy_profile_visibility: "members",
              privacy_show_email: false,
              privacy_show_activity: true,
              updated_at: "2026-12-01T00:00:00Z",
            },
          }),
        });
      }
      if (url.includes("/api/v1/auth/logout")) {
        expect(init?.method).toBe("POST");
        return Promise.resolve({
          ok: true,
          status: 200,
          json: async () => ({ message: "Signed out successfully." }),
        });
      }
      return Promise.resolve({
        ok: true,
        status: 200,
        json: async () => ({
          name: "Zenex 2.0",
          tagline: "Learn Together. Grow Together.",
          version: "0.2.0",
          environment: "test",
          api_prefix: "/api/v1",
          architecture: "modular-monolith",
          active_phase: "Phase 08",
        }),
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);
    await screen.findAllByText("Alice Learner");

    const desktopNav = screen.getByRole("navigation", { name: /primary navigation/i });
    expect(desktopNav).toHaveClass("min-h-0", "flex-1", "overflow-y-auto");
    const settingsLink = within(desktopNav).getByRole("link", { name: /settings/i });
    expect(settingsLink).toHaveAttribute("href", "/settings");

    const sidebar = desktopNav.closest("aside");
    expect(sidebar).not.toBeNull();
    const signOutBtn = within(sidebar!).getByRole("button", { name: /sign out/i });
    expect(signOutBtn.closest("div.shrink-0")).not.toBeNull();

    fireEvent.click(signOutBtn);
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/auth/logout"),
        expect.objectContaining({ method: "POST" }),
      );
    });
    expect(await screen.findByRole("heading", { name: /sign in to zenex/i })).toBeInTheDocument();
    expect(window.location.pathname).toBe("/login");
  });
});
