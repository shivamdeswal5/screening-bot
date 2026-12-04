import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { JobTemplate } from "../jobs.type";

export const UPDATE_JOB_ACTION = "jobs/updateJob";

export interface UpdateJobVariables {
  jobId: string;
  payload: {
    title?: string;
    mustHaveCompetencies?: string[];
    niceToHaveCompetencies?: string[];
  };
}

/** Partially update a job template via `PATCH /jobs/{jobId}`. */
export async function updateJobService({
  jobId,
  payload,
}: UpdateJobVariables): Promise<JobTemplate> {
  const { data } = await apiClient.patch<JobTemplate>(`/jobs/${jobId}`, payload);
  return data;
}

/** Mutation hook updating job competencies or title and syncing cached queries. */
export function useUpdateJobMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: [UPDATE_JOB_ACTION],
    mutationFn: updateJobService,
    onSuccess: async (updated) => {
      qc.setQueryData(queryKeys.jobs.detail(updated.id), updated);
      await qc.invalidateQueries({ queryKey: queryKeys.jobs.all });
    },
  });
}
