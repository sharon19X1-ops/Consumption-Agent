export default function DiscoveredTable({ discovered }) {
  if (!discovered || discovered.length === 0) return null;
  return (
    <>
      <h2>
        🔎 Discovered tools <span className="sub">(found locally)</span>
      </h2>
      <table>
        <thead>
          <tr>
            <th>Tool</th>
            <th>Evidence</th>
            <th>Tracked?</th>
          </tr>
        </thead>
        <tbody>
          {discovered.map((t, i) => (
            <tr key={i}>
              <td>
                <b>{t.name}</b>
              </td>
              <td>{t.evidence}</td>
              <td>
                <span className={`chip ${t.configured ? "yes" : "no"}`}>
                  {t.configured ? "tracked" : "not tracked"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
