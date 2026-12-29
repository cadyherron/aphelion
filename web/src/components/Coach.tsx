import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  addFootprints,
  api,
  ApiError,
  ZERO_FOOTPRINT,
  type ChatMessage,
  type InferenceFootprint,
  type ModelInfo,
  type ToolCall,
} from "../api";
import type { Footprint } from "../App";
import { describeChange, small, tonnes } from "../format";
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

const METHOD_NOTE =
  "Energy, emissions, and water used to run this conversation's AI model. Estimated from output tokens, " +
  "including hidden reasoning. Midpoint of 0.03–0.15 Wh per 1,000 tokens, " +
  "US-average grid (0.35 g CO₂e/Wh, EPA eGRID2023), and ~1.8 L of data-center cooling water per kWh.";

/** ⓘ button with a popover: opens on hover, keyboard focus, or tap; Escape closes. */
function InfoTip({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="info" onKeyDown={(e) => e.key === "Escape" && setOpen(false)}>
      <button
        type="button"
        className="info-btn"
        aria-label="How is this calculated?"
        aria-expanded={open}
        aria-describedby="chat-cost-note"
        onClick={() => setOpen((o) => !o)}
        onBlur={() => setOpen(false)}
      >
        ⓘ
      </button>
      <span id="chat-cost-note" role="tooltip" className={`info-pop${open ? " open" : ""}`}>
        {text}
      </span>
    </span>
  );
}

function ChatCost({ f }: { f: InferenceFootprint }) {
  return (
    <div className="chat-cost">
      <span className="chat-cost-label">This chat</span>
      <span>
        <strong>{small(f.wh)}</strong> Wh
      </span>
      <span>
        <strong>{small(f.co2e_g)}</strong> g CO₂e
      </span>
      <span>
        <strong>{small(f.water_ml)}</strong> mL water
      </span>
      <InfoTip text={METHOD_NOTE} />
    </div>
  );
}

export default function Coach({ fp, onBack }: { fp: Footprint; onBack: () => void }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chatCost, setChatCost] = useState<InferenceFootprint>(ZERO_FOOTPRINT);
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null);

  useEffect(() => {
    // Non-critical: if it fails, the label is simply hidden.
    api.model().then(setModelInfo, () => undefined);
  }, []);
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
      setChatCost((c) => addFootprints(c, r.footprint));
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
        <ChatCost f={chatCost} />
      </div>
      {modelInfo && (
        <p className="model-line">
          Answered by <strong>{modelInfo.model}</strong>
          {modelInfo.open_weight ? ", an open-weight model, " : " "}
          via {modelInfo.provider}
        </p>
      )}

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
