import { fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";

import { TooltipProvider } from "@eaos/ui";

import { UserMenu } from "./user-menu";

function Wrapper({ children }: { children: ReactNode }) {
  return <TooltipProvider>{children}</TooltipProvider>;
}

describe("UserMenu", () => {
  it("shows the authenticated user and signs out", () => {
    const onSignOut = vi.fn();
    render(<UserMenu name="Avery Admin" detail="OIDC session" onSignOut={onSignOut} />, {
      wrapper: Wrapper,
    });

    expect(screen.getByText("Avery Admin")).toBeInTheDocument();
    expect(screen.getByText("OIDC session")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Sign out Avery Admin" }));

    expect(onSignOut).toHaveBeenCalledOnce();
  });
});
