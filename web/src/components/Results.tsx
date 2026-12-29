import { useEffect, useState } from "react";
import { api, type Estimate } from "../api";
import type { Footprint } from "../App";
import { tonnes } from "../format";
import Breakdown from "./Breakdown";

type Props = { fp: Footprint; onAgent: () => void; onRefine: () => void; onRestart: () => void };

function Comparison({ you, avg }: { you: number; avg: number }) {
  const pct = Math.round(((you - avg) / avg) * 100);
  const rel = Math.abs(pct) < 3 ? "about the same as" : pct < 0 ? `${-pct}% below` : `${pct}% above`;
  return (
    <p className="comparison">
      That's <strong className={pct < -2 ? "good" : pct > 2 ? "bad" : ""}>{rel}</strong> the average American (
      {tonnes(avg)}) for the same categories.
    </p>
  );
}

export default function Results({ fp, onAgent, onRefine, onRestart }: Props) {
  const [benchmark, setBenchmark] = useState<Estimate | undefined>();

  useEffect(() => {
    // Non-critical: if it fails, the page simply shows no comparison.
    api.benchmark().then((b) => setBenchmark(b.estimate), () => undefined);
  }, []);

  return (
    <section className="results">
      <p className="step">{fp.source}</p>
      <h1 className="total">
        {tonnes(fp.estimate.total)} <span>CO₂e per year</span>
      </h1>
      {benchmark && <Comparison you={fp.estimate.total} avg={benchmark.total} />}
      <p className="muted small">
        Covers home energy, driving, flights and food. Goods and services aren't included, which is why the usual
        ~15 t US figure is higher.
      </p>

      <Breakdown estimate={fp.estimate} benchmark={benchmark} />

      {fp.assumptions.length > 0 && (
        <div className="assumptions">
          <h3>We filled in a few blanks</h3>
          <ul>
            {fp.assumptions.map((a) => (
              <li key={a.field}>Assumed {a.assumed}</li>
            ))}
          </ul>
          <button className="link" onClick={onRefine}>
            Refine my answers
          </button>
        </div>
      )}
      {fp.assumptions.length === 0 && (
        <p>
          <button className="link" onClick={onRefine}>
            Adjust these answers
          </button>
        </p>
      )}

      <div className="nav">
        <button className="ghost" onClick={onRestart}>
          Start over
        </button>
        <button className="primary" onClick={onAgent}>
          Find my biggest wins →
        </button>
      </div>
    </section>
  );
}
