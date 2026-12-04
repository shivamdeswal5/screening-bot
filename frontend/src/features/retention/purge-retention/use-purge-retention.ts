import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";

export const PURGE_RETENTION_ACTION = "retention/purge";

export interface RetentionPurgeResult {
  deletedJobsCount: number;
  cutoff: string;
}

/** Trigger manual retention cleanup via `POST /retention/purge`. */
export async function purgeRetentionService(retentionDays?: number): Promise<RetentionPurgeResult> {
  const params = retentionDays !== undefined ? { retentionDays } : undefined;
  const { data } = await apiClient.post<RetentionPurgeResult>("/retention/purge", undefined, {
    params,
  });
  return data;
}

/** Mutation hook purging expired jobs/files and refreshing cached workspaces. */
export function usePurgeRetentionMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: [PURGE_RETENTION_ACTION],
    mutationFn: purgeRetentionService,
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: queryKeys.jobs.all }),
        qc.invalidateQueries({ queryKey: queryKeys.columnMappings.all }),
      ]);
    },
  });
}
