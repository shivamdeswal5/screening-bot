import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { JobTemplate } from "../jobs.type";

export const LIST_JOBS_ACTION = "jobs/listJobs";

/** Fetch all job templates for the active tenant. */
export async function listJobsService(): Promise<JobTemplate[]> {
  const { data } = await apiClient.get<JobTemplate[]>("/jobs");
  return data;
}

/** Query hook returning all configured job screening templates. */
export function useListJobsQuery() {
  return useQuery({
    queryKey: queryKeys.jobs.all,
    queryFn: listJobsService,
  });
}
