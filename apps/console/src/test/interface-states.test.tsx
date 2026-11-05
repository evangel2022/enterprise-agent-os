import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { StatusBadge, EmptyState } from "@eaos/ui";
import { Compass } from "lucide-react";

import { PoliciesPage } from "../pages/policies-page";
import { renderWithProviders } from "../test/render";

describe("shared interface states", () => {
  it("renders an accessible semantic status badge", () => {
    renderWithProviders(<StatusBadge label="Ready" tone="success" />);
    expect(screen.getByText("Ready")).toBeInTheDocument();
  });

  it("renders an empty state heading and description", () => {
    renderWithProviders(
      <EmptyState icon={Compass} title="Nothing here" description="This surface has no records." />,
    );
    expect(screen.getByRole("heading", { name: "Nothing here" })).toBeInTheDocument();
    expect(screen.getByText("This surface has no records.")).toBeInTheDocument();
  });
});

describe("planned modules", () => {
  it("states clearly that Policies is not implemented", () => {
    renderWithProviders(<PoliciesPage />, { route: "/policies" });

    expect(screen.getByRole("heading", { name: "Policies" })).toBeInTheDocument();
    expect(screen.getByText("Not implemented")).toBeInTheDocument();
    expect(screen.getByText(/Policies is not part of Phase 1-A/)).toBeInTheDocument();
    expect(screen.getByText(/No data is requested, generated, or displayed/)).toBeInTheDocument();
  });
});
