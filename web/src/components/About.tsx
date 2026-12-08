import { useEffect, useRef, type ReactNode } from "react";

type Link = { href: string; title: string; note: string };

// Edit this list to add or remove links.
const LINKS: Link[] = [
  {
    href: "https://www.wri.org/insights/climate-friendly-choices-ranked",
    title: "19 Ways to Help the Climate, Ranked",
    note: "World Resources Institute",
  },
  {
    href: "https://greensoftware.foundation/articles/tokens-and-greens-measuring-the-impacts-of-agentic-ai/",
    title: "Tokens and Greens: Measuring the Impacts of Agentic AI",
    note: "The most efficient token is the one that was never generated",
  },
  {
    href: "https://www.epa.gov/egrid",
    title: "eGRID",
    note: "US EPA: Emissions from electricity in every state (our grid data)",
  },

  {
    href: "https://www.iea.org/reports/energy-and-ai",
    title: "Energy and AI",
    note: "International Energy Agency: How much power data centers and AI use",
  },
  {
    href: "https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator",
    title: "Greenhouse Gas Equivalencies Calculator",
    note: "US EPA: What a tonne of CO₂e looks like in everyday terms",
  },
];

const REPO = "https://github.com/cadyherron/aphelion";

/** External link: opens in a new tab so an in-progress chat isn't lost; marked with ↗. */
function External({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
      <span aria-hidden="true" className="ext">
        {" "}
        ↗
      </span>
      <span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

type Props = { open: boolean; onClose: () => void };

export default function About({ open, onClose }: Props) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      className="about"
      aria-labelledby="about-title"
      onClose={onClose} // Escape key
      onClick={(e) => e.target === ref.current && onClose()} // click on the backdrop
    >
      <div className="about-body">
        <div className="about-head">
          <h2 id="about-title">About Aphelion</h2>
          <button className="about-close" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </div>

        <p>
          Aphelion is a personal project by Julia Flanagan, Staff Software Engineer.
        </p>

        <h3>Tech Stack</h3>
        <ul className="about-list">
          <li>
            <strong>Frontend:</strong> React 18, TypeScript, Vite
          </li>
          <li>
            <strong>Backend:</strong> Python, FastAPI
          </li>
          <li>
            <strong>Agent:</strong> MiniMax-M3.1-Flash on Together AI
          </li>
          <li>
            <strong>Infrastructure:</strong> Terraform for GCP Cloud Run, Artifact Registry, and Secret Manager
          </li>          
        </ul>

        <h3>Learn more</h3>
        <ul className="about-links">
          {LINKS.map((l) => (
            <li key={l.href}>
              <External href={l.href}>{l.title}</External>
              <span className="about-note">{l.note}</span>
            </li>
          ))}
        </ul>

        <p className="about-footer">
          Estimates are approximate. <External href={REPO}>View the code on GitHub</External>
        </p>
      </div>
    </dialog>
  );
}
