import { useState } from "react";
import {
  formatClaimType,
  formatCurrency,
  formatDecision,
  formatStatus,
} from "./api";
import type { ClaimStatus, ClaimSummary } from "./types";

type StatusFilter = "all" | ClaimStatus;

interface QueueViewProps {
  claims: ClaimSummary[];
  loading: boolean;
  error: string | null;
  onSelectClaim: (claimId: string) => void;
}

const FILTERS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "waiting", label: "Waiting" },
  { value: "in_progress", label: "In progress" },
  { value: "waiting_for_sign_off", label: "Waiting for sign-off" },
  { value: "decided", label: "Decided" },
];

export function QueueView({
  claims,
  loading,
  error,
  onSelectClaim,
}: Readonly<QueueViewProps>) {
  const [filter, setFilter] = useState<StatusFilter>("all");

  const counts = {
    waiting: claims.filter((c) => c.status === "waiting").length,
    in_progress: claims.filter((c) => c.status === "in_progress").length,
    waiting_for_sign_off: claims.filter(
      (c) => c.status === "waiting_for_sign_off",
    ).length,
    decided: claims.filter((c) => c.status === "decided").length,
  };

  const visibleClaims =
    filter === "all" ? claims : claims.filter((c) => c.status === filter);

  return (
    <section aria-label="Claims queue">
      <div className="summary-grid">
        <div className="panel stat-card">
          <span className="stat-label">Waiting</span>
          <span className="stat-value waiting">{counts.waiting}</span>
        </div>
        <div className="panel stat-card">
          <span className="stat-label">In progress</span>
          <span className="stat-value in-progress">{counts.in_progress}</span>
        </div>
        <div className="panel stat-card">
          <span className="stat-label">Waiting for sign-off</span>
          <span className="stat-value sign-off">
            {counts.waiting_for_sign_off}
          </span>
        </div>
        <div className="panel stat-card">
          <span className="stat-label">Decided</span>
          <span className="stat-value decided">{counts.decided}</span>
        </div>
      </div>

      <div className="filter-bar" role="group" aria-label="Filter by status">
        {FILTERS.map((item) => (
          <button
            key={item.value}
            type="button"
            className={`filter-pill ${filter === item.value ? "active" : ""}`}
            onClick={() => {
              setFilter(item.value);
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      {error && (
        <p className="error-banner" role="alert">
          {error}
        </p>
      )}
      {loading && claims.length === 0 && !error && (
        <p className="claim-meta">Loading claims queue...</p>
      )}
      {!loading && visibleClaims.length === 0 && !error && (
        <div className="panel">
          <p className="claim-meta">No claims match this filter.</p>
        </div>
      )}

      <div className="queue-list">
        {visibleClaims.map((claim) => (
          <button
            key={claim.claim_id}
            type="button"
            className="queue-row"
            onClick={() => {
              onSelectClaim(claim.claim_id);
            }}
          >
            <span className="claim-id">{claim.claim_id}</span>
            <div>
              <div className="claim-summary-title">{claim.summary}</div>
              <div className="claim-meta">
                {claim.customer_name} · {formatClaimType(claim.claim_type)}
              </div>
            </div>
            <div className="claim-meta">
              {claim.decision ? (
                <span>
                  {formatDecision(claim.decision)}
                  {claim.payout !== null
                    ? ` · ${formatCurrency(claim.payout)}`
                    : ""}
                </span>
              ) : (
                <span>Submitted {claim.submitted_on}</span>
              )}
            </div>
            <span className="amount-cell">
              {formatCurrency(claim.amount_claimed)}
            </span>
            <span className={`badge badge-${claim.status}`}>
              {formatStatus(claim.status)}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}
