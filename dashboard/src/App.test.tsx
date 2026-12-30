import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type {
  ClaimDetail,
  ClaimSummary,
  CustomerDetail,
  HandlerRecord,
  PolicyDetail,
} from "./types";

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

const SAMPLE_DETAIL: ClaimDetail = {
  ...SAMPLE_CLAIMS[1],
  incident_location: "Prague, Czech Republic",
  story: "Suitcase arrived broken after connecting flight.",
  items: [
    { description: "Hard-shell suitcase", category: "baggage", amount: 1250 },
  ],
  documents: [
    {
      name: "Airline damage report",
      type: "carrier_report",
      content: "Confirmed damage on arrival in Prague.",
    },
  ],
  reason: "Covered baggage damage under the Premium plan after deductible.",
  policy_section: "Section 5. Baggage and Personal Effects",
  paid_at: null,
  signed_off_by: null,
  signed_off_at: null,
  steps: [
    {
      id: 1,
      kind: "tool",
      detail: "Read policy POL-2002.",
      created_at: "2026-07-20T10:00:00+00:00",
    },
  ],
};

const SAMPLE_POLICY: PolicyDetail = {
  policy_id: "POL-2002",
  customer_id: "CUS-3002",
  plan: "premium",
  plan_details: {
    plan: "premium",
    name: "UnderCover Premium",
    trip_cancellation_max: 5000,
    trip_delay_waiting_hours: 6,
    trip_delay_max: 800,
    baggage_delay_waiting_hours: 12,
    baggage_delay_max: 300,
    baggage_max: 1500,
    per_item_limit: 300,
    passport_max: 250,
    emergency_medical_max: 100000,
    deductible: 50,
  },
  deductible_applies_to: ["baggage", "emergency_medical"],
  add_ons: [],
  add_on_details: [],
  purchased_on: "2026-05-11",
  sold_through: "Northwind Airlines checkout",
  trip: {
    destination: "Prague, Czech Republic",
    departs_on: "2026-06-20",
    returns_on: "2026-06-29",
    trip_cost: 2650,
  },
  travelers: ["Tom Becker"],
  status: "active",
};

const SAMPLE_CUSTOMER: CustomerDetail = {
  customer_id: "CUS-3002",
  name: "Tom Becker",
  email: "tom.becker@example.com",
  phone: "+1 414 555 0187",
  date_of_birth: "1979-11-02",
  address: {
    street: "2210 North Farwell Avenue",
    city: "Milwaukee",
    state: "WI",
    zip: "53202",
  },
  customer_since: "2022-06-30",
  previous_claims: [
    {
      claim_id: "CLM-0238",
      filed_on: "2023-05-08",
      incident_date: "2023-04-29",
      claim_type: "trip_delay",
      summary: "Seven hour delay leaving Chicago",
      outcome: "approved",
      amount_paid: 215,
    },
  ],
};

const SAMPLE_HANDLERS: HandlerRecord[] = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "Senior Claims Handler",
    email: "dana.whitfield@undercover.example",
    can_approve_over_limit: true,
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

it("opens claim detail, displays activity steps, and completes handler sign-off", async () => {
  const signedOffDetail: ClaimDetail = {
    ...SAMPLE_DETAIL,
    status: "decided",
    paid_amount: 1200,
    paid_at: "2026-07-20T10:05:00+00:00",
    signed_off_by: "Dana Whitfield",
    signed_off_at: "2026-07-20T10:05:00+00:00",
  };

  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation((url: string, init?: RequestInit) => {
      if (url === "/api/claims") {
        return Promise.resolve(new Response(JSON.stringify(SAMPLE_CLAIMS)));
      }
      if (url === "/api/claims/CLM-1002") {
        return Promise.resolve(new Response(JSON.stringify(SAMPLE_DETAIL)));
      }
      if (url === "/api/policies/POL-2002") {
        return Promise.resolve(new Response(JSON.stringify(SAMPLE_POLICY)));
      }
      if (url === "/api/customers/CUS-3002") {
        return Promise.resolve(new Response(JSON.stringify(SAMPLE_CUSTOMER)));
      }
      if (url === "/api/handlers") {
        return Promise.resolve(new Response(JSON.stringify(SAMPLE_HANDLERS)));
      }
      if (url === "/api/claims/CLM-1002/sign-off" && init?.method === "POST") {
        return Promise.resolve(new Response(JSON.stringify(signedOffDetail)));
      }
      return Promise.resolve(new Response("{}", { status: 404 }));
    }),
  );

  render(<App />);
  fireEvent.click(await screen.findByText("CLM-1002"));

  expect(
    await screen.findByText("Suitcase arrived broken after connecting flight."),
  ).toBeDefined();
  expect(screen.getByText("Read policy POL-2002.")).toBeDefined();
  expect(await screen.findByText("UnderCover Premium")).toBeDefined();
  expect(screen.getByText("CLM-0238")).toBeDefined();
  expect(
    screen.getByText("Section 5. Baggage and Personal Effects"),
  ).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));
  expect(await screen.findByText("Paid $1,200.00")).toBeDefined();
  expect(screen.getByText("Dana Whitfield")).toBeDefined();

  fireEvent.click(screen.getByRole("button", { name: "Back to queue" }));
  expect(await screen.findByText("CLM-1001")).toBeDefined();
});

it("shows an error banner when the backend is unavailable", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<App />);
  expect(
    await screen.findByText("Unable to load claims from the backend."),
  ).toBeDefined();
});
