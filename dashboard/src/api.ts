import type {
  ClaimDecision,
  ClaimStatus,
  ClaimSummary,
  InstructionsResponse,
} from "./types";

const usdFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

export function formatCurrency(amount: number): string {
  return usdFormatter.format(amount);
}

export function formatStatus(status: ClaimStatus): string {
  switch (status) {
    case "waiting":
      return "Waiting";
    case "in_progress":
      return "In progress";
    case "waiting_for_sign_off":
      return "Waiting for sign-off";
    case "decided":
      return "Decided";
  }
}

export function formatDecision(decision: ClaimDecision): string {
  switch (decision) {
    case "approve":
      return "Approved";
    case "decline":
      return "Declined";
    case "refer":
      return "Referred";
  }
}

export function formatClaimType(claimType: string): string {
  return claimType
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    throw new Error(`Request failed with status ${String(response.status)}`);
  }
  return (await response.json()) as T;
}

export function fetchClaims(): Promise<ClaimSummary[]> {
  return requestJson<ClaimSummary[]>("/api/claims");
}

export function fetchInstructions(): Promise<InstructionsResponse> {
  return requestJson<InstructionsResponse>("/api/instructions");
}
