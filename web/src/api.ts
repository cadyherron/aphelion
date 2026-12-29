// Typed client for the agent-api service.

const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "/api";

export type Option = { value: string; label: string; detail?: string };
export type Field = {
  id: string;
  label: string;
  options: Option[];
  /** "search" = type-ahead picker (many options); default = button group. */
  input?: "search";
  placeholder?: string;
};
export type Question = { id: string; prompt: string; fields: Field[] };

export type Profile = Record<string, unknown>;
export type Assumption = { field: string; assumed: string };

export const CATEGORIES = ["electricity", "heating", "driving", "flights", "diet"] as const;
export type Category = (typeof CATEGORIES)[number];
export type Estimate = Record<Category, number> & { total: number };

export type Answers = Record<string, string>;
export type ModelInfo = { model: string; provider: string; open_weight: boolean };
export type Persona = { id: string; label: string; blurb: string; answers: Answers; profile: Profile; estimate: Estimate };

/** Footprint of running the coach model itself (ranges, per output token). */
export type InferenceFootprint = {
  output_tokens: number;
  /** Midpoints of the ranges below; what the UI shows. */
  wh: number;
  co2e_g: number;
  water_ml: number;
  wh_low: number;
  wh_high: number;
  co2e_g_low: number;
  co2e_g_high: number;
  water_ml_low: number;
  water_ml_high: number;
};

export const ZERO_FOOTPRINT: InferenceFootprint = {
  output_tokens: 0,
  wh: 0,
  co2e_g: 0,
  water_ml: 0,
  wh_low: 0,
  wh_high: 0,
  co2e_g_low: 0,
  co2e_g_high: 0,
  water_ml_low: 0,
  water_ml_high: 0,
};

export function addFootprints(a: InferenceFootprint, b: InferenceFootprint): InferenceFootprint {
  const out = { ...a };
  for (const k of Object.keys(out) as (keyof InferenceFootprint)[]) out[k] = a[k] + b[k];
  return out;
}

export type ToolCall ={ name: string; arguments: string; result: Record<string, unknown> };
export type ChatMessage = { role: "user" | "assistant"; content: string; toolCalls?: ToolCall[] };

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(`${status}: ${detail}`);
  }

  /** Errors whose detail is a user-facing message (rate limits, coach unavailable). */
  get isFriendly(): boolean {
    return this.status === 429 || this.status === 503;
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const data = await resp.json();
      if (typeof data.detail === "string") detail = data.detail;
      // FastAPI validation errors: [{loc: ["body", "messages", 1, "content"], msg: "..."}]
      else if (Array.isArray(data.detail))
        detail = data.detail
          .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg}`)
          .join("; ");
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(resp.status, detail);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  questions: () => request<Question[]>("/questions"),
  personas: () => request<Persona[]>("/personas"),
  benchmark: () => request<{ label: string; estimate: Estimate }>("/benchmark"),
  /** Which model answers in the coach (public labels only). */
  model: () => request<ModelInfo>("/model"),
  intake: (answers: Record<string, string>) =>
    request<{ profile: Profile; assumptions: Assumption[]; estimate: Estimate }>("/intake", { answers }),
  chat: (profile: Profile, assumptions: Assumption[], messages: ChatMessage[]) =>
    request<{ reply: string; tool_calls: ToolCall[]; footprint: InferenceFootprint }>("/chat", {
      profile,
      assumptions,
      messages: messages.map(({ role, content }) => ({ role, content })),
    }),
};
