import { getCurrentUserId } from "../hooks/useCurrentUser";

// The API URL the *browser* reaches the backend on. This runs on the
// host machine, not inside the backend container, so it must be
// localhost -- see .env.example.
const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

/** A thin, typed wrapper over fetch. No HTTP client library -- see README. */
export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  const userId = getCurrentUserId();
  if (userId) {
    headers.set("X-User-Id", userId);
  }

  const response = await fetch(`${API_URL}${path}`, { ...options, headers });

  if (!response.ok) {
    const body = await response.text();
    throw new ApiError(response.status, body || response.statusText);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}
