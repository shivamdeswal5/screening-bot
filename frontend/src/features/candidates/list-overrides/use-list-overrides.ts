import { useQuery } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { OverrideRecord } from "../candidates.type";

export const LIST_OVERRIDES_ACTION = "candidates/listOverrides";

/** Fetch HR status override audit history for a candidate. */
export async function listOverridesService(candidateId: string): Promise<OverrideRecord[]> {
  const { data } = await apiClient.get<OverrideRecord[]>(`/candidates/${candidateId}/overrides`);
  return data;
}

/** Query hook fetching chronological HR overrides for the inspected candidate. */
export function useListOverridesQuery(candidateId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.candidates.overrides(candidateId ?? ""),
    queryFn: () => listOverridesService(candidateId!),
    enabled: Boolean(candidateId),
  });
}
