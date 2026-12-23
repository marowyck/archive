import type { SWRConfiguration } from "swr";
import useSWR, { mutate } from "swr";
import type { User } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly detail?: Record<string, string>,
  ) {
    super(message);
  }
}

const BASE = "/api/v1";
let csrfToken = "";

/** FastAPI sends text for our errors and a list for validation errors. */
function explain(status: number, detail: unknown): string {
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object" && "message" in detail) return String(detail.message);
  if (Array.isArray(detail) && detail.length > 0) {
    const { loc, msg } = detail[0] as { loc?: unknown[]; msg?: string };
    const field = String(loc?.at(-1) ?? "").replaceAll("_", " ");
    const text = (msg ?? "is not valid").replace(/^Value error, /, "");
    return field ? `${field.charAt(0).toUpperCase()}${field.slice(1)}: ${text}` : text;
  }
  return status >= 500 ? "Archive is not responding. Try again in a moment." : "The request failed.";
}

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const isForm = body instanceof FormData;
  const headers: Record<string, string> = { "x-csrf-token": csrfToken };
  if (body !== undefined && !isForm) headers["content-type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers,
      body: isForm ? body : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Could not reach Archive. Check your connection.", 0);
  }
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(explain(response.status, data?.detail), response.status, data?.detail);
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body),
  delete: <T = void>(path: string) => request<T>("DELETE", path),
};

export function useApi<T>(path: string | null, options?: SWRConfiguration<T, ApiError>) {
  return useSWR<T, ApiError>(path, api.get, {
    revalidateOnFocus: false,
    shouldRetryOnError: false,
    ...options,
  });
}

export function useUser() {
  return useApi<User>("/auth/me", { onSuccess: rememberUser });
}

export function rememberUser(user: User) {
  csrfToken = user.csrf_token;
}

/** Refresh every cached request whose path starts with one of the prefixes. */
export function refresh(...prefixes: string[]) {
  return mutate((key) => typeof key === "string" && prefixes.some((p) => key.startsWith(p)));
}

export function forgetEverything() {
  csrfToken = "";
  return mutate(() => true, undefined, { revalidate: false });
}

export function query(values: Record<string, string | number | string[] | null | undefined>) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) {
    if (Array.isArray(value)) value.forEach((item) => params.append(key, item));
    else if (value !== null && value !== undefined && value !== "") params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}
