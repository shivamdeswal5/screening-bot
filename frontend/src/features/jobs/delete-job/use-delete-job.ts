import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";

export const DELETE_JOB_ACTION = "jobs/deleteJob";

/** Delete a job template, candidates, results, and workbook via `DELETE /jobs/{jobId}`. */
export async function deleteJobService(jobId: string): Promise<void> {
  await apiClient.delete(`/jobs/${jobId}`);
}

/** Mutation hook deleting a job template and invalidating the jobs workspace. */
export function useDeleteJobMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: [DELETE_JOB_ACTION],
    mutationFn: deleteJobService,
    onSuccess: async (_data, jobId) => {
      qc.removeQueries({ queryKey: queryKeys.jobs.detail(jobId) });
      qc.removeQueries({ queryKey: queryKeys.candidates.resultsBase(jobId) });
      await qc.invalidateQueries({ queryKey: queryKeys.jobs.all });
    },
  });
}
