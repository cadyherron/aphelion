import { useEffect, useState } from "react";
import { api, type Persona } from "../api";
import type { Footprint } from "../App";
import { tonnes } from "../format";

type Props = { onQuestions: () => void; onPersona: (fp: Footprint) => void };

export default function Start({ onQuestions, onPersona }: Props) {
  const [personas, setPersonas] = useState<Persona[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.personas().then(setPersonas, (e: Error) => setError(e.message));
  }, []);

  return (
    <section className="start">
      <h1>What's your carbon footprint, and how can you shrink it?</h1>
      <p className="lede">Get an estimate in under a minute, then talk it through with an agent.</p>

      <button className="primary big" onClick={onQuestions}>
        Answer 5 quick questions
      </button>

      <p className="divider">or start from a persona</p>

      {error && <p className="error">Couldn't load personas ({error}).</p>}
      <div className="personas">
        {(personas ?? []).map((p) => (
          <button
            key={p.id}
            className="persona"
            onClick={() =>
              onPersona({ profile: p.profile, estimate: p.estimate, assumptions: [], source: p.label, answers: p.answers })
            }
          >
            <span className="persona-name">{p.label}</span>
            <span className="persona-blurb">{p.blurb}</span>
            <span className="persona-total">{tonnes(p.estimate.total)} CO₂e / year</span>
          </button>
        ))}
        {!personas && !error && <p className="muted">Loading…</p>}
      </div>
      <blockquote className="etymology">
        <p className="etymology-head">
          <span className="etymology-word">aph·​elion</span>
          <span className="etymology-pos">noun</span>
        </p>
        <p className="etymology-def">
          The point farthest from the Sun in the path of an orbiting celestial body, such as a planet.
        </p>
      </blockquote>
    </section>
  );
}
