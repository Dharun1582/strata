// All calls go to the Strata API. In development Vite proxies /api to it, so
// cookies are same-origin. For a separately hosted API, set VITE_API_URL.
const BASE = (import.meta.env.VITE_API_URL ?? "") + "/api";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

type Options = { method?: string; body?: unknown; signal?: AbortSignal };

export async function api<T>(path: string, { method = "GET", body, signal }: Options = {}): Promise<T> {
  const res = await fetch(BASE + path, {
    method,
    credentials: "include",
    signal,
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (res.status === 204) return undefined as T;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    let message = res.statusText || "Request failed";
    const detail = data?.detail;
    if (typeof detail === "string") message = detail;
    else if (Array.isArray(detail) && detail[0]?.msg) message = detail[0].msg;
    throw new ApiError(res.status, message);
  }
  return data as T;
}

export const loginUrl = (provider = "google") => `${BASE}/auth/${provider}/login`;
