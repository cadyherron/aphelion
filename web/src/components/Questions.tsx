import { useEffect, useState } from "react";
import { api, type Answers, type Question } from "../api";
import type { Footprint } from "../App";
import SearchSelect from "./SearchSelect";

const NOT_SURE = "not_sure";

// `initialAnswers` pre-fills the buttons (e.g. a persona's answers, or the user's own when refining).
type Props = { initialAnswers?: Answers; onBack: () => void; onDone: (fp: Footprint) => void };

export default function Questions({ initialAnswers, onBack, onDone }: Props) {
  const [questions, setQuestions] = useState<Question[] | null>(null);
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Answers>(initialAnswers ?? {});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.questions().then(setQuestions, (e: Error) => setError(e.message));
  }, []);

  if (error) return <p className="error">Something went wrong: {error}</p>;
  if (!questions) return <p className="muted">Loading…</p>;

  const q = questions[index];
  const isLast = index === questions.length - 1;
  // Hide the miles question for people who don't drive.
  const fields = q.fields.filter((f) => !(f.id === "miles" && answers.vehicle === "none"));

  async function submit() {
    setSubmitting(true);
    setError(null);
    try {
      const r = await api.intake(answers);
      onDone({ ...r, source: "Your answers", answers });
    } catch (e) {
      setError((e as Error).message);
      setSubmitting(false);
    }
  }

  return (
    <section className="questions">
      <div className="progress" aria-label={`Question ${index + 1} of ${questions.length}`}>
        {questions.map((_, i) => (
          <span key={i} className={i <= index ? "done" : ""} />
        ))}
      </div>
      <p className="step">
        {index + 1} of {questions.length}
      </p>
      <h2>{q.prompt}</h2>

      {fields.map((f) => (
        <fieldset key={f.id} className="field">
          {q.fields.length > 1 && <legend>{f.label}</legend>}
          {f.input === "search" ? (
            <SearchSelect
              label={f.label}
              options={f.options.filter((o) => o.value !== NOT_SURE)}
              notSure={f.options.find((o) => o.value === NOT_SURE)}
              value={answers[f.id]}
              placeholder={f.placeholder}
              onChange={(v) => setAnswers({ ...answers, [f.id]: v })}
            />
          ) : (
          <div className="choices" role="radiogroup" aria-label={f.label}>
            {f.options.map((o) => {
              const selected = answers[f.id] === o.value;
              return (
                <button
                  key={o.value}
                  role="radio"
                  aria-checked={selected}
                  className={`choice${selected ? " selected" : ""}${o.value === NOT_SURE ? " unsure" : ""}`}
                  onClick={() => setAnswers({ ...answers, [f.id]: o.value })}
                >
                  <span>{o.label}</span>
                  {o.detail && <small>{o.detail}</small>}
                </button>
              );
            })}
          </div>
          )}
        </fieldset>
      ))}

      <p className="hint">Skip anything you're not sure about. We'll use a typical value and tell you.</p>

      <div className="nav">
        <button className="ghost" onClick={() => (index === 0 ? onBack() : setIndex(index - 1))}>
          Back
        </button>
        {isLast ? (
          <button className="primary" onClick={submit} disabled={submitting}>
            {submitting ? "Calculating…" : "See my footprint"}
          </button>
        ) : (
          <button className="primary" onClick={() => setIndex(index + 1)}>
            Next
          </button>
        )}
      </div>
    </section>
  );
}
