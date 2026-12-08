import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, ApiError, type ChatMessage, type ToolCall } from "../api";
import type { Footprint } from "../App";
import { describeChange, tonnes } from "../format";
import RichText from "./RichText";

const MAX_MESSAGES = 20; // mirrors the API's turn cap
const STARTERS = [
  "What's my single biggest lever?",
  "What could I change this month, cheaply?",
  "How much would going vegetarian save?",
];

function Calculations({ calls }: { calls: ToolCall[] }) {
  const sims = calls.filter((c) => c.name === "simulate_change" && typeof c.result.delta_kg_per_year === "number");
  if (!sims.length) return null;
  return (
    <ul className="calcs" aria-label="Calculations">
      {sims.map((c, i) => {
        const delta = c.result.delta_kg_per_year as number;
        return (
          <li key={i}>
            <span className="calc-tag">calculated</span> {describeChange(c.arguments)}:{" "}
            <strong className={delta < 0 ? "good" : "bad"}>
              {delta < 0 ? "−" : "+"}
              {tonnes(Math.abs(delta))}/yr
            </strong>
          </li>
        );
      })}
    </ul>
  );
}

export default function Coach({ fp, onBack }: { fp: Footprint; onBack: () => void }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // Braces matter: newer browsers return a Promise from scrollIntoView, and an effect
    // must return nothing or a cleanup function.
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, pending]);

  const atLimit = messages.length >= MAX_MESSAGES - 1;

  async function send(text: string) {
    const content = text.trim();
    if (!content || pending || atLimit) return;
    const next: ChatMessage[] = [...messages, { role: "user", content }];
    setMessages(next);
    setDraft("");
    setPending(true);
    setError(null);
    try {
      const r = await api.chat(fp.profile, fp.assumptions, next);
      setMessages([...next, { role: "assistant", content: r.reply, toolCalls: r.tool_calls }]);
    } catch (e) {
      setError(
        e instanceof ApiError && e.isFriendly
          ? e.detail
          : `Couldn't reach the coach (${(e as Error).message}). Try again.`,
      );
      setMessages(messages); // roll back so they can retry
      setDraft(content);
    } finally {
      setPending(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    void send(draft);
  }

  return (
    <section className="coach">
      <div className="coach-summary">
        <button className="link" onClick={onBack}>
          ← Breakdown
        </button>
        <span>
          {fp.source}: <strong>{tonnes(fp.estimate.total)}</strong> CO₂e/yr
        </span>
      </div>

      <div className="messages" aria-live="polite">
        {messages.length === 0 && (
          <div className="starters">
            <p className="muted">Ask anything about your footprint.</p>
            {STARTERS.map((s) => (
              <button key={s} className="choice" onClick={() => void send(s)}>
                {s}
              </button>
            ))}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            {m.role === "assistant" && m.toolCalls && <Calculations calls={m.toolCalls} />}
            <div className="bubble">{m.role === "assistant" ? <RichText text={m.content} /> : m.content}</div>
          </div>
        ))}
        {pending && (
          <div className="msg assistant">
            <div className="bubble typing">Running the numbers…</div>
          </div>
        )}
        {error && <p className="error">{error}</p>}
        <div ref={endRef} />
      </div>

      <form className="composer" onSubmit={onSubmit}>
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={atLimit ? "Conversation limit reached. Start over to keep going." : "Ask your coach…"}
          maxLength={2000}
          disabled={pending || atLimit}
          aria-label="Message"
        />
        <button className="primary" disabled={pending || atLimit || !draft.trim()}>
          Send
        </button>
      </form>
    </section>
  );
}
