import { apiClient } from "@/config/axios";
import type { HealthStatus } from "./check-health.type";

/** Fetch live API, PostgreSQL, and Redis health from FastAPI `/health`. */
export async function checkHealthService(): Promise<HealthStatus> {
  const { data } = await apiClient.get<HealthStatus>("/health");
  return data;
}
