import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { createTestQueryClient } from "../test/render";
import { AuthGate } from "./auth-gate";

const authState = vi.hoisted(() => ({
  current: {
    isLoading: false,
    isAuthenticated: false,
    activeNavigator: undefined as string | undefined,
    user: null as {
      access_token: string;
      profile: { sub: string; name?: string; preferred_username?: string; email?: string };
    } | null,
    error: null as Error | null,
    signinRedirect: vi.fn(),
    removeUser: vi.fn().mockResolvedValue(undefined),
  },
}));

vi.mock("react-oidc-context", () => ({
  useAuth: () => authState.current,
}));

function resetAuth() {
  authState.current = {
    isLoading: false,
    isAuthenticated: false,
    activeNavigator: undefined,
    user: null,
    error: null,
    signinRedirect: vi.fn(),
    removeUser: vi.fn().mockResolvedValue(undefined),
  };
}

describe("AuthGate", () => {
  beforeEach(() => {
    resetAuth();
  });

  it("shows the login entry when unauthenticated and starts sign-in", () => {
    render(
      <AuthGate queryClient={createTestQueryClient()}>
        <div>Protected console</div>
      </AuthGate>,
    );

    expect(screen.queryByText("Protected console")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Continue with Keycloak" }));
    expect(authState.current.signinRedirect).toHaveBeenCalledOnce();
  });

  it("renders the protected console for an authenticated user", () => {
    authState.current = {
      ...authState.current,
      isAuthenticated: true,
      user: {
        access_token: "test-access-token",
        profile: {
          sub: "user-1",
          name: "Avery Admin",
          preferred_username: "avery",
          email: "avery@example.invalid",
        },
      },
    };

    render(
      <AuthGate queryClient={createTestQueryClient()}>
        <div>Protected console</div>
      </AuthGate>,
    );

    expect(screen.getByText("Protected console")).toBeInTheDocument();
  });

  it("shows a session-expired notice for the unauthenticated state", async () => {
    window.sessionStorage.setItem(
      "eaos.auth.notice",
      "Your session has expired. Sign in again to continue.",
    );

    render(
      <AuthGate queryClient={createTestQueryClient()}>
        <div>Protected console</div>
      </AuthGate>,
    );

    await waitFor(() =>
      expect(screen.getByRole("status")).toHaveTextContent("Your session has expired."),
    );
  });
});
