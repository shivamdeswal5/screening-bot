import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/config/query-client";
import { checkHealthService } from "./check-health.service";

/** Poll API health every 30s for the persistent rail status indicator. */
export function useCheckHealthQuery() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: checkHealthService,
    refetchInterval: 30_000,
    retry: false,
  });
}
