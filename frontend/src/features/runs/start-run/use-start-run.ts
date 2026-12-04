import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { BatchRun } from "../runs.type";

export const START_RUN_ACTION = "runs/startRun";

export interface StartRunVariables {
  jobId: string;
  resumeOnly?: boolean;
}

/** Launch or resume an asynchronous Celery screening batch for a job. */
export async function startRunService({
  jobId,
  resumeOnly = true,
}: StartRunVariables): Promise<BatchRun> {
  const { data } = await apiClient.post<BatchRun>(`/jobs/${jobId}/runs`, {
    resumeOnly,
  });
  return data;
}

/** Mutation hook dispatching a screening batch and priming the batch-status cache. */
export function useStartRunMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: [START_RUN_ACTION],
    mutationFn: startRunService,
    onSuccess: async (batch) => {
      qc.setQueryData(queryKeys.runs.detail(batch.id), batch);
      await qc.invalidateQueries({
        queryKey: queryKeys.candidates.resultsBase(batch.jobId),
      });
    },
  });
}
