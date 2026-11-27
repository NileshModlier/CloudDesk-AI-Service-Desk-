export function Hero() {
  return (
    <div className="hero wrap" id="top">
      <p className="kicker">
        <i />
        Technical case study
      </p>
      <h1>
        The ticket commits. <span>The event follows.</span> A person approves the write.
      </h1>
      <p className="lede">
        CloudDesk is a service desk for support agents. Tickets live in Cloud Spanner. A Java API publishes the change
        only after the commit. A LangGraph assistant can draft a reply, a queue, or a priority, and it cannot write
        until a person reviews it. One OpenTelemetry trace crosses the portal, the assistant, and the ticket API on
        Cloud Run.
      </p>
      <div className="hero-actions">
        <a className="btn primary" href="#architecture">
          Walk the architecture
        </a>
        <a className="btn" href="#evaluation">
          See the evaluation
        </a>
      </div>
      <ul className="audience" aria-label="Written for">
        {["Cloud engineers", "Backend engineers", "Platform engineers", "Google Cloud recruiters", "AI engineers", "Enterprise architects"].map(
          (label) => (
            <li key={label}>{label}</li>
          ),
        )}
      </ul>
      <div className="stage" aria-hidden="true">
        <svg viewBox="0 0 980 280">
          <defs>
            <linearGradient id="wire" x1="0" y1="0" x2="1" y2="0">
              <stop offset="0" stopColor="#6ff0e2" />
              <stop offset="0.5" stopColor="#8eb6ff" />
              <stop offset="1" stopColor="#cbbdff" />
            </linearGradient>
          </defs>
          <path className="flow" d="M150 78 H300" stroke="url(#wire)" strokeWidth="2" fill="none" />
          <path className="flow" d="M450 78 H600" stroke="url(#wire)" strokeWidth="2" fill="none" />
          <path className="flow" d="M750 110 V170 H600" stroke="#ffb15e" strokeWidth="2" fill="none" />
          <path className="flow" d="M150 200 H820" stroke="#6ff0e2" strokeWidth="1.5" fill="none" opacity="0.7" />
          <Node x={40} y={48} title="Portal" sub="Next.js" fill="#8eb6ff" />
          <Node x={310} y={48} title="Assistant" sub="FastAPI" fill="#cbbdff" />
          <Node x={610} y={48} title="Ticket API" sub="Spring Boot" fill="#6ff0e2" />
          <Node x={610} y={168} title="Spanner" sub="then Pub/Sub" fill="#ffb15e" />
          <text x={40} y={248} fill="#6f7c98" fontSize="13" fontFamily="IBM Plex Mono, monospace">
            traceparent travels with the call. The collector writes Cloud Trace.
          </text>
        </svg>
      </div>
    </div>
  );
}

function Node({ x, y, title, sub, fill }: { x: number; y: number; title: string; sub: string; fill: string }) {
  return (
    <g>
      <rect x={x} y={y} width="140" height="64" rx="16" fill="rgba(8,12,22,0.9)" stroke={fill} />
      <circle className="node-pulse" cx={x + 18} cy={y + 32} r="4" fill={fill} />
      <text x={x + 32} y={y + 28} fill="#f3f6ff" fontSize="15" fontFamily="Manrope, sans-serif">
        {title}
      </text>
      <text x={x + 32} y={y + 48} fill="#a7b3ce" fontSize="12" fontFamily="IBM Plex Mono, monospace">
        {sub}
      </text>
    </g>
  );
}
