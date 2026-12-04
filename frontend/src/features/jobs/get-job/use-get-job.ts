import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { JobTemplate } from "../jobs.type";

export const GET_JOB_ACTION = "jobs/getJob";

/** Fetch a single job template by UUID. */
export async function getJobService(jobId: string): Promise<JobTemplate> {
  const { data } = await apiClient.get<JobTemplate>(`/jobs/${jobId}`);
  return data;
}

/** Query hook for a single job template detail view. */
export function useGetJobQuery(jobId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.jobs.detail(jobId ?? ""),
    queryFn: () => getJobService(jobId!),
    enabled: Boolean(jobId),
  });
}
