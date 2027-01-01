import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

export type Occurrence = components["schemas"]["OccurrenceOut"];

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

// Every failed call becomes one ApiError, so screens never parse responses.
const throwOnError: Middleware = {
  async onResponse({ response }) {
    if (response.ok) return;
    const body = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      body?.error?.code ?? "unknown",
      body?.error?.message ?? "Something went wrong. Try again.",
    );
  },
};

export const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export const api = createClient<paths>({
  baseUrl: API_URL,
  credentials: "include", // send the login cookie
  fetch: (request) => fetch(request), // look it up per call, so MSW can step in
});
api.use(throwOnError);
