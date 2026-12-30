import { useEffect, useState } from "react";
import {
  fetchClaim,
  fetchCustomer,
  fetchHandlers,
  fetchPolicy,
  formatClaimType,
  formatCurrency,
  formatDecision,
  formatStatus,
  signOffClaim,
} from "./api";
import type {
  ClaimDetail,
  ClaimStep,
  CustomerDetail,
  HandlerRecord,
  PolicyDetail,
} from "./types";

interface ClaimDetailViewProps {
  claimId: string;
  onBack: () => void;
}

const STEP_POLL_MS = 2500;

function paymentLabel(claim: ClaimDetail): string {
  if (claim.paid_amount !== null) {
    return `Paid ${formatCurrency(claim.paid_amount)}`;
  }
  if (claim.status === "waiting_for_sign_off") {
    return "Waiting for sign-off";
  }
  return "Not paid";
}

function DecisionPanel({
  claim,
  handlers,
  selectedHandler,
  signingOff,
  onSelectHandler,
  onSignOff,
}: Readonly<{
  claim: ClaimDetail;
  handlers: HandlerRecord[];
  selectedHandler: string;
  signingOff: boolean;
  onSelectHandler: (handlerId: string) => void;
  onSignOff: () => void;
}>) {
  return (
    <article className="panel">
      <h3 className="section-title">Decision</h3>
      {claim.decision ? (
        <div className="decision-body">
          <div className="decision-row">
            <span className="badge badge-decided">
              {formatDecision(claim.decision)}
            </span>
            <span className="mono decision-payout">
              {formatCurrency(claim.payout ?? 0)}
            </span>
            <span className="claim-meta">{paymentLabel(claim)}</span>
          </div>
          <p className="body-text">{claim.reason}</p>
          {claim.policy_section && (
            <p className="claim-meta">
              Policy section: <strong>{claim.policy_section}</strong>
            </p>
          )}
          {claim.signed_off_by && (
            <p className="claim-meta">
              Signed off by <strong>{claim.signed_off_by}</strong>
            </p>
          )}
        </div>
      ) : (
        <p className="claim-meta">No decision recorded yet.</p>
      )}

      {claim.status === "waiting_for_sign_off" && (
        <div className="sign-off-box">
          <p className="sign-off-note">
            This payout exceeds $1,000.00 and requires a claims handler to sign
            off before payment is released.
          </p>
          <div className="sign-off-controls">
            <label htmlFor="handler-select" className="stat-label">
              Handler
            </label>
            <select
              id="handler-select"
              className="handler-select"
              value={selectedHandler}
              onChange={(event) => {
                onSelectHandler(event.target.value);
              }}
            >
              {handlers.map((handler) => (
                <option key={handler.handler_id} value={handler.handler_id}>
                  {handler.name} ({handler.role})
                </option>
              ))}
            </select>
            <button
              type="button"
              className="primary-button"
              disabled={signingOff || !selectedHandler}
              onClick={onSignOff}
            >
              {signingOff ? "Signing off..." : "Sign off and pay"}
            </button>
          </div>
        </div>
      )}
    </article>
  );
}

function ActivityPanel({ steps }: Readonly<{ steps: ClaimStep[] }>) {
  return (
    <article className="panel">
      <h3 className="section-title">Agent activity</h3>
      {steps.length === 0 ? (
        <p className="claim-meta">No agent activity yet.</p>
      ) : (
        <ol className="step-list">
          {steps.map((step) => (
            <li key={step.id} className="step-item">
              <div className="step-meta">
                <span className="step-kind">{step.kind}</span>
                <span className="mono claim-meta">{step.created_at}</span>
              </div>
              <div className="step-detail">{step.detail}</div>
            </li>
          ))}
        </ol>
      )}
    </article>
  );
}

function PolicyPanel({ policy }: Readonly<{ policy: PolicyDetail }>) {
  return (
    <article className="panel">
      <h3 className="section-title">Policy</h3>
      <dl className="meta-grid">
        <div>
          <dt>Policy ID</dt>
          <dd className="mono">{policy.policy_id}</dd>
        </div>
        <div>
          <dt>Plan</dt>
          <dd>{policy.plan_details.name}</dd>
        </div>
        <div>
          <dt>Destination</dt>
          <dd>{policy.trip.destination}</dd>
        </div>
        <div>
          <dt>Trip dates</dt>
          <dd className="mono">
            {policy.trip.departs_on} to {policy.trip.returns_on}
          </dd>
        </div>
        <div>
          <dt>Trip cost</dt>
          <dd className="mono">{formatCurrency(policy.trip.trip_cost)}</dd>
        </div>
        <div>
          <dt>Deductible</dt>
          <dd className="mono">
            {formatCurrency(policy.plan_details.deductible)}
          </dd>
        </div>
        <div>
          <dt>Add-ons</dt>
          <dd>
            {policy.add_on_details.length > 0
              ? policy.add_on_details.map((a) => a.name).join(", ")
              : "None"}
          </dd>
        </div>
        <div>
          <dt>Travelers</dt>
          <dd>{policy.travelers.join(", ")}</dd>
        </div>
      </dl>
    </article>
  );
}

function CustomerPanel({ customer }: Readonly<{ customer: CustomerDetail }>) {
  return (
    <article className="panel">
      <h3 className="section-title">Customer history</h3>
      <p className="claim-meta">
        {customer.name} · Customer since {customer.customer_since}
      </p>
      {customer.previous_claims.length === 0 ? (
        <p className="claim-meta">No previous claims.</p>
      ) : (
        <ul className="item-list">
          {customer.previous_claims.map((prev) => (
            <li key={prev.claim_id} className="item-row">
              <div>
                <div className="claim-summary-title">
                  <span className="mono">{prev.claim_id}</span> · {prev.summary}
                </div>
                <div className="claim-meta">
                  {prev.incident_date} · {formatClaimType(prev.claim_type)} ·{" "}
                  {prev.outcome}
                </div>
              </div>
              <span className="mono">{formatCurrency(prev.amount_paid)}</span>
            </li>
          ))}
        </ul>
      )}
    </article>
  );
}

export function ClaimDetailView({
  claimId,
  onBack,
}: Readonly<ClaimDetailViewProps>) {
  const [claim, setClaim] = useState<ClaimDetail | null>(null);
  const [policy, setPolicy] = useState<PolicyDetail | null>(null);
  const [customer, setCustomer] = useState<CustomerDetail | null>(null);
  const [handlers, setHandlers] = useState<HandlerRecord[]>([]);
  const [selectedHandler, setSelectedHandler] = useState("");
  const [signingOff, setSigningOff] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchClaim(claimId)
      .then((claimData) => {
        if (!active) return;
        setClaim(claimData);
        setError(null);
        return Promise.all([
          fetchPolicy(claimData.policy_id),
          fetchCustomer(claimData.customer_id),
          fetchHandlers(),
        ]).then(([policyData, customerData, handlersData]) => {
          if (!active) return;
          setPolicy(policyData);
          setCustomer(customerData);
          setHandlers(handlersData);
          if (handlersData.length > 0) {
            setSelectedHandler(handlersData[0].handler_id);
          }
        });
      })
      .catch(() => {
        if (!active) return;
        setError("Unable to load claim details.");
      });
    return () => {
      active = false;
    };
  }, [claimId]);

  const isInProgress = claim?.status === "in_progress";
  useEffect(() => {
    if (!isInProgress) return;
    let active = true;
    const timer = window.setInterval(() => {
      void fetchClaim(claimId)
        .then((updated) => {
          if (active) setClaim(updated);
        })
        .catch(() => {
          // Keep last known claim state during background poll.
        });
    }, STEP_POLL_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [claimId, isInProgress]);

  const handleSignOff = () => {
    if (!claim || !selectedHandler) return;
    setSigningOff(true);
    setError(null);
    void signOffClaim(claim.claim_id, selectedHandler)
      .then((updated) => {
        setClaim(updated);
      })
      .catch(() => {
        setError("Unable to complete handler sign-off.");
      })
      .finally(() => {
        setSigningOff(false);
      });
  };

  if (error && !claim) {
    return (
      <section className="panel" aria-label="Claim detail">
        <button type="button" className="back-button" onClick={onBack}>
          Back to queue
        </button>
        <p className="error-banner" role="alert">
          {error}
        </p>
      </section>
    );
  }

  if (!claim) {
    return (
      <section className="panel" aria-label="Claim detail">
        <p className="claim-meta">Loading claim {claimId}...</p>
      </section>
    );
  }

  return (
    <section className="detail-layout" aria-label="Claim detail">
      <div className="detail-top-bar">
        <button type="button" className="back-button" onClick={onBack}>
          Back to queue
        </button>
        <span className={`badge badge-${claim.status}`}>
          {formatStatus(claim.status)}
        </span>
      </div>

      {error && (
        <p className="error-banner" role="alert">
          {error}
        </p>
      )}

      <div className="panel detail-hero">
        <div>
          <span className="claim-id">{claim.claim_id}</span>
          <h2 className="detail-title">{claim.summary}</h2>
          <p className="claim-meta">
            {claim.customer_name} · {formatClaimType(claim.claim_type)} ·
            Incident {claim.incident_date} in {claim.incident_location} ·
            Submitted {claim.submitted_on}
          </p>
        </div>
        <div className="hero-amount">
          <span className="stat-label">Amount claimed</span>
          <span className="stat-value">
            {formatCurrency(claim.amount_claimed)}
          </span>
        </div>
      </div>

      <div className="detail-grid">
        <div className="detail-column">
          <DecisionPanel
            claim={claim}
            handlers={handlers}
            selectedHandler={selectedHandler}
            signingOff={signingOff}
            onSelectHandler={setSelectedHandler}
            onSignOff={handleSignOff}
          />

          <article className="panel">
            <h3 className="section-title">Customer story</h3>
            <p className="body-text">{claim.story}</p>
          </article>

          <article className="panel">
            <h3 className="section-title">Items claimed</h3>
            <ul className="item-list">
              {claim.items.map((item) => (
                <li
                  key={`${item.description}-${String(item.amount)}`}
                  className="item-row"
                >
                  <div>
                    <div className="claim-summary-title">
                      {item.description}
                    </div>
                    <div className="claim-meta">
                      {formatClaimType(item.category)}
                    </div>
                  </div>
                  <span className="mono">{formatCurrency(item.amount)}</span>
                </li>
              ))}
            </ul>
          </article>

          <article className="panel">
            <h3 className="section-title">Supporting documents</h3>
            <div className="doc-list">
              {claim.documents.map((doc) => (
                <div key={doc.name} className="doc-card">
                  <div className="doc-header">
                    <strong>{doc.name}</strong>
                    <span className="claim-meta">
                      {formatClaimType(doc.type)}
                    </span>
                  </div>
                  <p className="doc-content">{doc.content}</p>
                </div>
              ))}
            </div>
          </article>
        </div>

        <div className="detail-column">
          <ActivityPanel steps={claim.steps} />
          {policy && <PolicyPanel policy={policy} />}
          {customer && <CustomerPanel customer={customer} />}
        </div>
      </div>
    </section>
  );
}
