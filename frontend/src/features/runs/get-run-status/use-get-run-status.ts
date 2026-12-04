import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { BatchRunStatus } from "@/common/batch-run-status.enum";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { BatchRun } from "../runs.type";

export const GET_RUN_STATUS_ACTION = "runs/getRunStatus";

/** Fetch progress and outcome counts for an active or completed batch run. */
export async function getRunStatusService(batchRunId: string): Promise<BatchRun> {
  const { data } = await apiClient.get<BatchRun>(`/runs/${batchRunId}`);
  return data;
}

/**
 * Poll batch run status every 2 seconds until completed, syncing candidate
 * results as candidates finish screening.
 */
export function useGetRunStatusQuery(jobId: string | undefined, batchRunId: string | null) {
  const qc = useQueryClient();
  const prevProcessedRef = useRef<number>(-1);

  const query = useQuery({
    queryKey: queryKeys.runs.detail(batchRunId ?? ""),
    queryFn: () => getRunStatusService(batchRunId!),
    enabled: Boolean(batchRunId),
    refetchInterval: (q) => {
      const data = q.state.data;
      if (!data) {
        return 2_000;
      }
      return data.status === BatchRunStatus.COMPLETED ? false : 2_000;
    },
  });

  useEffect(() => {
    const data = query.data;
    if (!data || !jobId) {
      return;
    }
    if (
      prevProcessedRef.current !== data.processedCount ||
      data.status === BatchRunStatus.COMPLETED
    ) {
      prevProcessedRef.current = data.processedCount;
      void qc.invalidateQueries({
        queryKey: queryKeys.candidates.resultsBase(jobId),
      });
    }
  }, [query.data, jobId, qc]);

  return query;
}
