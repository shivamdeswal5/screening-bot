import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ScreeningStatus } from "@/common/screening-status.enum";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { OverrideRecord } from "../candidates.type";

export const OVERRIDE_CANDIDATE_ACTION = "candidates/overrideCandidate";

export interface OverrideCandidateVariables {
  jobId: string;
  candidateId: string;
  newStatus: ScreeningStatus;
  note: string;
}

/** Submit an audited HR status override via `POST /candidates/{id}/override`. */
export async function overrideCandidateService({
  candidateId,
  newStatus,
  note,
}: OverrideCandidateVariables): Promise<OverrideRecord> {
  const { data } = await apiClient.post<OverrideRecord>(`/candidates/${candidateId}/override`, {
    newStatus,
    note,
  });
  return data;
}

/** Mutation hook saving an HR override and refreshing both results and audit trail. */
export function useOverrideCandidateMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: [OVERRIDE_CANDIDATE_ACTION],
    mutationFn: overrideCandidateService,
    onSuccess: async (_record, variables) => {
      await Promise.all([
        qc.invalidateQueries({
          queryKey: queryKeys.candidates.resultsBase(variables.jobId),
        }),
        qc.invalidateQueries({
          queryKey: queryKeys.candidates.overrides(variables.candidateId),
        }),
      ]);
    },
  });
}
