export const CHECK_HEALTH_ACTION = "health/checkHealth";

export interface HealthStatus {
  status: string;
  postgresOk: boolean;
  redisOk: boolean;
  timestamp: string;
}
