export type ClaimStatus =
  "waiting" | "in_progress" | "waiting_for_sign_off" | "decided";

export type ClaimDecision = "approve" | "decline" | "refer";

export interface ClaimSummary {
  claim_id: string;
  policy_id: string;
  customer_id: string;
  customer_name: string;
  claim_type: string;
  submitted_on: string;
  incident_date: string;
  summary: string;
  amount_claimed: number;
  status: ClaimStatus;
  decision: ClaimDecision | null;
  payout: number | null;
  paid_amount: number | null;
}

export interface ClaimItem {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface ClaimStep {
  id: number;
  kind: string;
  detail: string;
  created_at: string;
}

export interface ClaimDetail extends ClaimSummary {
  incident_location: string;
  story: string;
  items: ClaimItem[];
  documents: ClaimDocument[];
  reason: string | null;
  policy_section: string | null;
  paid_at: string | null;
  signed_off_by: string | null;
  signed_off_at: string | null;
  steps: ClaimStep[];
}

export interface PlanDetails {
  plan: string;
  name: string;
  trip_cancellation_max: number;
  trip_delay_waiting_hours: number;
  trip_delay_max: number;
  baggage_delay_waiting_hours: number;
  baggage_delay_max: number;
  baggage_max: number;
  per_item_limit: number;
  passport_max: number;
  emergency_medical_max: number;
  deductible: number;
}

export interface AddOnDetail {
  add_on: string;
  name: string;
  effect: string;
}

export interface PolicyDetail {
  policy_id: string;
  customer_id: string;
  plan: string;
  plan_details: PlanDetails;
  deductible_applies_to: string[];
  add_ons: string[];
  add_on_details: AddOnDetail[];
  purchased_on: string;
  sold_through: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
  status: string;
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  incident_date: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface CustomerDetail {
  customer_id: string;
  name: string;
  email: string;
  phone: string;
  date_of_birth: string;
  address: {
    street: string;
    city: string;
    state: string;
    zip: string;
  };
  customer_since: string;
  previous_claims: PreviousClaim[];
}

export interface HandlerRecord {
  handler_id: string;
  name: string;
  role: string;
  email: string;
  can_approve_over_limit: boolean;
}

export interface InstructionsResponse {
  instructions: string;
}
