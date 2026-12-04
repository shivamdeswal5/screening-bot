import { useMutation } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";
import type { MappingPreview } from "../jobs.type";

export const PREVIEW_MAPPING_ACTION = "jobs/previewMapping";

export interface PreviewMappingVariables {
  jobId: string;
  file: File;
  sheetName?: string;
}

/** Inspect an uploaded Excel sheet and receive auto-detected column mappings. */
export async function previewMappingService({
  jobId,
  file,
  sheetName,
}: PreviewMappingVariables): Promise<MappingPreview> {
  const form = new FormData();
  form.append("file", file);
  if (sheetName) {
    form.append("sheet_name", sheetName);
  }
  const { data } = await apiClient.post<MappingPreview>(`/jobs/${jobId}/preview-mapping`, form);
  return data;
}

/** Mutation hook previewing sheet tabs, header rows, and mapping confidence. */
export function usePreviewMappingMutation() {
  return useMutation({
    mutationKey: [PREVIEW_MAPPING_ACTION],
    mutationFn: previewMappingService,
  });
}
