import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { ClaimSummary } from "./types";

const SAMPLE_CLAIMS: ClaimSummary[] = [
  {
    claim_id: "CLM-1001",
    policy_id: "POL-2001",
    customer_id: "CUS-3001",
    customer_name: "Maya Patel",
    claim_type: "trip_delay",
    submitted_on: "2026-06-24",
    incident_date: "2026-06-18",
    summary: "Flight home canceled by the airline",
    amount_claimed: 420,
    status: "waiting",
    decision: null,
    payout: null,
    paid_amount: null,
  },
  {
    claim_id: "CLM-1002",
    policy_id: "POL-2002",
    customer_id: "CUS-3002",
    customer_name: "Tom Becker",
    claim_type: "baggage",
    submitted_on: "2026-07-20",
    incident_date: "2026-06-21",
    summary: "Damaged suitcase on arrival",
    amount_claimed: 1250,
    status: "waiting_for_sign_off",
    decision: "approve",
    payout: 1200,
    paid_amount: null,
  },
];

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("renders the claims queue, formats USD amounts, and filters by status", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation((url: string) => {
      if (url === "/api/claims") {
        return Promise.resolve(new Response(JSON.stringify(SAMPLE_CLAIMS)));
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({ instructions: "Follow policy wording." }),
        ),
      );
    }),
  );

  render(<App />);

  expect(await screen.findByText("CLM-1001")).toBeDefined();
  expect(screen.getByText("$420.00")).toBeDefined();
  expect(screen.getByText("$1,250.00")).toBeDefined();
  expect(screen.getByText("Approved · $1,200.00")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Waiting for sign-off" }));
  expect(screen.queryByText("CLM-1001")).toBeNull();
  expect(screen.getByText("CLM-1002")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Decided" }));
  expect(screen.getByText("No claims match this filter.")).toBeDefined();
});

it("switches to the read-only agent instructions view", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation((url: string) => {
      if (url === "/api/instructions") {
        return Promise.resolve(
          new Response(
            JSON.stringify({ instructions: "Use policy wording only." }),
          ),
        );
      }
      return Promise.resolve(new Response(JSON.stringify(SAMPLE_CLAIMS)));
    }),
  );

  render(<App />);
  await screen.findByText("CLM-1001");

  fireEvent.click(screen.getByRole("button", { name: "Agent instructions" }));
  expect(await screen.findByText("Use policy wording only.")).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("shows an error banner when the backend is unavailable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<App />);
  expect(
    await screen.findByText("Unable to load claims from the backend."),
  ).toBeDefined();
});
