const metrics = [
  ["50", "Customers"],
  ["8", "Agents"],
  ["300", "Tickets"],
  ["2", "Events"],
  ["56", "Tests"],
  ["75%", "Approval rate"],
];

export function Metrics() {
  return (
    <section id="metrics" className="wrap" aria-labelledby="metrics-title">
      <div className="section-h">
        <div className="index">01 — Metrics</div>
        <div>
          <h2 id="metrics-title">Counts from the repository</h2>
          <p>
            The seed is fixed at SEED 42: 47 of the 50 customers are active. The approval rate is the scripted gate, two
            approvals and one edit out of four reviews, not live traffic. Fifty-five tests run in GitHub Actions. One
            Playwright path sits beside them.
          </p>
        </div>
      </div>
      <div className="metrics">
        {metrics.map(([value, label]) => (
          <article className="metric" key={label}>
            <b>{value}</b>
            <span>{label}</span>
          </article>
        ))}
      </div>
    </section>
  );
}
