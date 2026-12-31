"use client";
import useSWR, { mutate as globalMutate } from "swr";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) { super(message); }
}

async function request(method: string, path: string, body?: unknown): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { "X-BriefReady": "1", ...(body === undefined ? {} : { "Content-Type": "application/json" }) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "offline", "Could not reach the server. Check your connection and try again.");
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new ApiError(response.status, payload?.error?.code ?? "server_error",
      payload?.error?.message ?? "The server did not respond properly. Please try again in a moment.");
  }
  return response;
}

export async function api<T = void>(method: "GET" | "POST" | "PATCH" | "PUT" | "DELETE", path: string, body?: unknown): Promise<T> {
  const response = await request(method, path, body);
  return response.status === 204 ? (undefined as T) : response.json();
}

export const download = async (path: string) => (await request("GET", path)).blob();

export function useApi<T>(path: string | null) {
  return useSWR<T, ApiError>(path, (p: string) => api<T>("GET", p), {
    revalidateOnFocus: false,
    shouldRetryOnError: (e: ApiError) => e.status === 0 || e.status >= 500,
    errorRetryCount: 2,
  });
}

/** After a change inside a project, refresh everything on screen that belongs to it. */
export const refreshProject = (id: string) =>
  globalMutate((key) => typeof key === "string" && (key === "/dashboard" || key === `/projects/${id}` || key.startsWith(`/projects/${id}/`)));

export const clearCache = () => globalMutate(() => true, undefined, { revalidate: false });

export const messageOf = (e: unknown) => (e instanceof Error ? e.message : "Something went wrong. Please try again.");
