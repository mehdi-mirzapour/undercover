interface InstructionsViewProps {
  instructions: string;
  loading: boolean;
  error: string | null;
}

export function InstructionsView({
  instructions,
  loading,
  error,
}: Readonly<InstructionsViewProps>) {
  return (
    <section className="panel" aria-label="Agent instructions">
      <h2 className="section-title">Agent instructions</h2>
      <p className="section-subtitle">
        Read-only instructions currently used by the UnderCover Agent.
      </p>
      {error && (
        <p className="error-banner" role="alert">
          {error}
        </p>
      )}
      {loading && !error && (
        <p className="claim-meta">Loading instructions...</p>
      )}
      {!loading && !error && (
        <pre className="instructions-box">{instructions}</pre>
      )}
    </section>
  );
}
