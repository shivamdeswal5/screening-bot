import axios, { AxiosError } from "axios";
import { env } from "@/config/env";

/** Normalized API error payload surfaced to UI notifications and forms. */
export interface ApiError {
  message: string;
  status: number | null;
}

/** Shared Axios client preconfigured for FastAPI camelCase JSON endpoints. */
export const apiClient = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 30_000,
});

interface FastApiErrorBody {
  detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
}

/** Extract a human-readable error message from an unknown Axios/runtime error. */
export function extractApiError(error: unknown): ApiError {
  if (error instanceof AxiosError) {
    const status = error.response?.status ?? null;
    const data = error.response?.data as FastApiErrorBody | undefined;

    if (typeof data?.detail === "string" && data.detail.trim().length > 0) {
      return { message: data.detail, status };
    }

    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      const joined = data.detail
        .map((item) => item.msg)
        .filter((msg): msg is string => Boolean(msg))
        .join("; ");
      if (joined.length > 0) {
        return { message: joined, status };
      }
    }

    if (error.message) {
      return { message: error.message, status };
    }
  }

  if (error instanceof Error && error.message) {
    return { message: error.message, status: null };
  }

  return { message: "An unexpected network error occurred.", status: null };
}
