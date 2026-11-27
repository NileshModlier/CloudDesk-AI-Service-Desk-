"use client";

import { useEffect, useState } from "react";

const links = [
  ["Problem", "#problem"],
  ["Architecture", "#architecture"],
  ["Spanner", "#spanner"],
  ["Events", "#events"],
  ["Assistant", "#assistant"],
  ["Traces", "#tracing"],
  ["Cloud Run", "#cloudrun"],
  ["Evaluation", "#evaluation"],
];

export function Nav() {
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header className={scrolled ? "nav scrolled" : "nav"}>
      <a className="brand" href="#top">
        <span className="mark" aria-hidden="true" />
        CloudDesk
      </a>
      <button className="menu-btn" type="button" aria-expanded={open} onClick={() => setOpen((value) => !value)}>
        {open ? "Close" : "Menu"}
      </button>
      <nav className={open ? "nav-links open" : "nav-links"} aria-label="Case study">
        {links.map(([label, href]) => (
          <a key={href} href={href} onClick={() => setOpen(false)}>
            {label}
          </a>
        ))}
      </nav>
    </header>
  );
}
