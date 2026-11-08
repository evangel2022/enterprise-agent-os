import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { LoginPage } from "./login-page";

describe("LoginPage", () => {
  it("starts the authorization-code flow", () => {
    const onSignIn = vi.fn();
    render(<LoginPage onSignIn={onSignIn} />);

    fireEvent.click(screen.getByRole("button", { name: "Continue with Keycloak" }));

    expect(onSignIn).toHaveBeenCalledOnce();
  });

  it("renders signing-in, error, and expiry states", () => {
    render(
      <LoginPage
        onSignIn={() => undefined}
        isSigningIn
        error="OIDC discovery failed."
        notice="Your session has expired. Sign in again to continue."
      />,
    );

    expect(screen.getByRole("button", { name: "Redirecting to Keycloak…" })).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent("OIDC discovery failed.");
    expect(screen.getByRole("status")).toHaveTextContent("Your session has expired.");
  });
});
