export default function AlertBanner({ alerts }) {
  if (!alerts || alerts.length === 0) return null;
  return (
    <>
      <h2>⚠️ Connectivity alerts</h2>
      {alerts.map((a, i) => (
        <div className="alert" key={i}>
          <b>{a.provider}</b> — {a.error}
        </div>
      ))}
    </>
  );
}
