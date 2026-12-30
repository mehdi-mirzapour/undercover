import { useEffect, useState } from "react";
import { fetchClaims, fetchInstructions } from "./api";
import { ClaimDetailView } from "./ClaimDetailView";
import { InstructionsView } from "./InstructionsView";
import { QueueView } from "./QueueView";
import type { ClaimSummary } from "./types";

type ActiveTab = "queue" | "instructions";

const POLL_INTERVAL_MS = 4000;

export function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>("queue");
  const [selectedClaimId, setSelectedClaimId] = useState<string | null>(null);
  const [claims, setClaims] = useState<ClaimSummary[]>([]);
  const [claimsLoading, setClaimsLoading] = useState(true);
  const [claimsError, setClaimsError] = useState<string | null>(null);

  const [instructions, setInstructions] = useState<string | null>(null);
  const [instructionsError, setInstructionsError] = useState<string | null>(
    null,
  );

  useEffect(() => {
    if (activeTab !== "queue" || selectedClaimId !== null) return;
    let active = true;

    const load = () => {
      void fetchClaims()
        .then((data) => {
          if (!active) return;
          setClaims(data);
          setClaimsError(null);
        })
        .catch(() => {
          if (!active) return;
          setClaimsError("Unable to load claims from the backend.");
        })
        .finally(() => {
          if (active) setClaimsLoading(false);
        });
    };

    load();
    const timer = window.setInterval(load, POLL_INTERVAL_MS);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [activeTab, selectedClaimId]);

  useEffect(() => {
    if (activeTab !== "instructions" || instructions !== null) return;
    let active = true;
    void fetchInstructions()
      .then((data) => {
        if (!active) return;
        setInstructions(data.instructions);
        setInstructionsError(null);
      })
      .catch(() => {
        if (!active) return;
        setInstructionsError("Unable to load agent instructions.");
      });
    return () => {
      active = false;
    };
  }, [activeTab, instructions]);

  const renderMain = () => {
    if (activeTab === "instructions") {
      return (
        <InstructionsView
          instructions={instructions ?? ""}
          loading={instructions === null && instructionsError === null}
          error={instructionsError}
        />
      );
    }
    if (selectedClaimId) {
      return (
        <ClaimDetailView
          claimId={selectedClaimId}
          onBack={() => {
            setSelectedClaimId(null);
          }}
        />
      );
    }
    return (
      <QueueView
        claims={claims}
        loading={claimsLoading}
        error={claimsError}
        onSelectClaim={(claimId) => {
          setSelectedClaimId(claimId);
        }}
      />
    );
  };

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="brand-lockup">
          <h1 className="brand-title">UnderCover</h1>
          <p className="brand-tagline">Travel insurance claims desk</p>
        </div>
        <nav className="nav-tabs" aria-label="Primary navigation">
          <button
            type="button"
            className={`nav-tab ${activeTab === "queue" ? "active" : ""}`}
            onClick={() => {
              setActiveTab("queue");
              setSelectedClaimId(null);
            }}
          >
            Claims queue
          </button>
          <button
            type="button"
            className={`nav-tab ${activeTab === "instructions" ? "active" : ""}`}
            onClick={() => {
              setActiveTab("instructions");
              setSelectedClaimId(null);
            }}
          >
            Agent instructions
          </button>
        </nav>
      </header>

      <main>{renderMain()}</main>
    </div>
  );
}
