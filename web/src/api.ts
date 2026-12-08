// Typed client for the agent-api service.

const BASE = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "/api";

export type Option = { value: string; label: string; detail?: string };
export type Field = { id: string; label: string; options: Option[] };
export type Question = { id: string; prompt: string; fields: Field[] };

export type Profile = Record<string, unknown>;
export type Assumption = { field: string; assumed: string };

export const CATEGORIES = ["electricity", "heating", "driving", "flights", "diet"] as const;
export type Category = (typeof CATEGORIES)[number];
export type Estimate = Record<Category, number> & { total: number };

export type Persona = { id: string; label: string; blurb: string; profile: Profile; estimate: Estimate };

export type ToolCall = { name: string; arguments: string; result: Record<string, unknown> };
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
  intake: (answers: Record<string, string>) =>
    request<{ profile: Profile; assumptions: Assumption[]; estimate: Estimate }>("/intake", { answers }),
  chat: (profile: Profile, assumptions: Assumption[], messages: ChatMessage[]) =>
    request<{ reply: string; tool_calls: ToolCall[] }>("/chat", {
      profile,
      assumptions,
      messages: messages.map(({ role, content }) => ({ role, content })),
    }),
};
