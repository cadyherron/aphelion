import { useState } from "react";
import type { Assumption, Estimate, Profile } from "./api";
import Start from "./components/Start";
import Questions from "./components/Questions";
import Results from "./components/Results";
import Coach from "./components/Coach";
import About from "./components/About";

export type Footprint = { profile: Profile; estimate: Estimate; assumptions: Assumption[]; source: string };

type Step = { name: "start" } | { name: "questions" } | { name: "results"; fp: Footprint } | { name: "coach"; fp: Footprint };

export default function App() {
  const [step, setStep] = useState<Step>({ name: "start" });
  const [aboutOpen, setAboutOpen] = useState(false);

  return (
    <div className="app">
      <header className="masthead">
        <button className="wordmark" onClick={() => setStep({ name: "start" })}>
          Aphelion
        </button>
        <button className="nav-link" onClick={() => setAboutOpen(true)} aria-haspopup="dialog">
          About
        </button>
      </header>
      {/* A dialog, not a page, so opening it never loses an in-progress chat. */}
      <About open={aboutOpen} onClose={() => setAboutOpen(false)} />
      <main>
        {step.name === "start" && (
          <Start onQuestions={() => setStep({ name: "questions" })} onPersona={(fp) => setStep({ name: "results", fp })} />
        )}
        {step.name === "questions" && (
          <Questions onBack={() => setStep({ name: "start" })} onDone={(fp) => setStep({ name: "results", fp })} />
        )}
        {step.name === "results" && (
          <Results
            fp={step.fp}
            onCoach={() => setStep({ name: "coach", fp: step.fp })}
            onRefine={() => setStep({ name: "questions" })}
            onRestart={() => setStep({ name: "start" })}
          />
        )}
        {step.name === "coach" && <Coach fp={step.fp} onBack={() => setStep({ name: "results", fp: step.fp })} />}
      </main>
    </div>
  );
}
