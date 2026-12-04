import { useQuery } from "@tanstack/react-query";
import type { ScreeningStatus } from "@/common/screening-status.enum";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { CandidateResult } from "../candidates.type";

export const LIST_RESULTS_ACTION = "candidates/listResults";

export interface ListResultsParams {
  jobId: string;
  status?: ScreeningStatus | "all";
  minScore?: number | null;
  search?: string;
}

/** Fetch ranked, filtered candidate screening results for a job opening. */
export async function listResultsService({
  jobId,
  status,
  minScore,
  search,
}: ListResultsParams): Promise<CandidateResult[]> {
  const params: Record<string, string | number> = {};
  if (status && status !== "all") {
    params.status = status;
  }
  if (minScore !== null && minScore !== undefined && minScore > 0) {
    params.minScore = minScore;
  }
  if (search && search.trim().length > 0) {
    params.search = search.trim();
  }

  const { data } = await apiClient.get<CandidateResult[]>(`/jobs/${jobId}/results`, { params });
  return data;
}

/** Query hook fetching candidate screening outcomes filtered on the backend. */
export function useListResultsQuery(
  jobId: string | undefined,
  filters: {
    status: ScreeningStatus | "all";
    minScore: number | null;
    search: string;
  }
) {
  return useQuery({
    queryKey: queryKeys.candidates.results(jobId ?? "", filters),
    queryFn: () =>
      listResultsService({
        jobId: jobId!,
        status: filters.status,
        minScore: filters.minScore,
        search: filters.search,
      }),
    enabled: Boolean(jobId),
  });
}
