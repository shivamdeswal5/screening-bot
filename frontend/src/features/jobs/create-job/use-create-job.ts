import { useMutation, useQueryClient } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { JobTemplate } from "../jobs.type";

export const CREATE_JOB_ACTION = "jobs/createJob";

export interface CreateJobPayload {
  title: string;
  mustHaveCompetencies: string[];
  niceToHaveCompetencies: string[];
}

/** Create a new job template via `POST /jobs`. */
export async function createJobService(payload: CreateJobPayload): Promise<JobTemplate> {
  const { data } = await apiClient.post<JobTemplate>("/jobs", payload);
  return data;
}

/** Mutation hook to create a job template and refresh the jobs list. */
export function useCreateJobMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: [CREATE_JOB_ACTION],
    mutationFn: createJobService,
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: queryKeys.jobs.all });
    },
  });
}
