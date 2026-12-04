import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ColumnField } from "@/common/column-field.enum";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";
import type { ImportCandidatesResult } from "../jobs.type";

export const IMPORT_CANDIDATES_ACTION = "jobs/importCandidates";

export interface ImportCandidatesVariables {
  jobId: string;
  file: File;
  sheetName: string;
  headerRowIndex: number;
  confirmedMapping: Partial<Record<ColumnField, string>>;
  saveMapping: boolean;
  mappingName?: string;
}

/** Import candidate rows from Excel using HR-confirmed column mapping. */
export async function importCandidatesService({
  jobId,
  file,
  sheetName,
  headerRowIndex,
  confirmedMapping,
  saveMapping,
  mappingName,
}: ImportCandidatesVariables): Promise<ImportCandidatesResult> {
  const form = new FormData();
  form.append("file", file);
  form.append("sheet_name", sheetName);
  form.append("header_row_index", String(headerRowIndex));
  form.append("mapping_json", JSON.stringify(confirmedMapping));
  form.append("save_mapping", String(saveMapping));
  if (mappingName && mappingName.trim().length > 0) {
    form.append("mapping_name", mappingName.trim());
  }

  const { data } = await apiClient.post<ImportCandidatesResult>(`/jobs/${jobId}/import`, form);
  return data;
}

/** Mutation hook importing Excel rows and invalidating job, results, and mappings caches. */
export function useImportCandidatesMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationKey: [IMPORT_CANDIDATES_ACTION],
    mutationFn: importCandidatesService,
    onSuccess: async (_result, variables) => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: queryKeys.jobs.detail(variables.jobId) }),
        qc.invalidateQueries({ queryKey: queryKeys.jobs.all }),
        qc.invalidateQueries({
          queryKey: queryKeys.candidates.resultsBase(variables.jobId),
        }),
        qc.invalidateQueries({ queryKey: queryKeys.columnMappings.all }),
      ]);
    },
  });
}
