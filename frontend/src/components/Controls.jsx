export default function Controls({ start, end, onStart, onEnd, onRun, loading, providers }) {
  return (
    <div className="controls">
      <div className="field">
        <label>Start</label>
        <input type="date" value={start} onChange={(e) => onStart(e.target.value)} />
      </div>
      <div className="field">
        <label>End</label>
        <input type="date" value={end} onChange={(e) => onEnd(e.target.value)} />
      </div>
      <button className="run" onClick={onRun} disabled={loading}>
        {loading ? "Running…" : "Run report"}
      </button>
      {providers && (
        <div className="provider-status">
          {providers.map((p) => (
            <span
              key={p.provider}
              className={`chip ${p.configured ? "yes" : "no"}`}
              title={p.configured ? "credentials present" : "no credentials"}
            >
              {p.provider}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
