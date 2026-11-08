import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type * as QueriesModule from "../lib/queries";

import { AgentsPage } from "./agents-page";
import { renderWithProviders } from "../test/render";

vi.mock("../lib/queries", async () => {
  const actual = await vi.importActual<typeof QueriesModule>("../lib/queries");
  return {
    ...actual,
    useAgentsQuery: () => ({
      isError: true,
      isPending: false,
      isFetching: false,
      isFetchingNextPage: false,
      error: new Error("Agent API unavailable"),
      data: undefined,
      refetch: vi.fn(),
      fetchNextPage: vi.fn(),
    }),
  };
});

describe("Agents page error state", () => {
  it("shows an API error state instead of an endless loading state", () => {
    renderWithProviders(<AgentsPage />, { route: "/agents" });

    expect(screen.getByText("The agent inventory couldn’t be loaded")).toBeInTheDocument();
    expect(screen.queryByText("Loading…")).not.toBeInTheDocument();
  });
});
