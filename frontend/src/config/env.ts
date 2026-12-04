/** Runtime environment configuration resolved from Vite env variables. */
export const env = {
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api",
} as const;
