import { useMutation } from "@tanstack/react-query";
import { apiClient } from "@/config/axios";

export const EXPORT_RESULTS_ACTION = "jobs/exportResults";

export interface ExportResultsVariables {
  jobId: string;
  fallbackFilename?: string;
}

function parseFilenameFromHeader(headerValue: unknown): string | null {
  if (typeof headerValue !== "string") {
    return null;
  }
  const match = /filename="([^"]+)"/i.exec(headerValue);
  return match?.[1] ?? null;
}

/** Download the original Excel workbook with screening columns appended. */
export async function exportResultsService({
  jobId,
  fallbackFilename,
}: ExportResultsVariables): Promise<string> {
  const response = await apiClient.get<Blob>(`/jobs/${jobId}/export`, {
    responseType: "blob",
  });

  const downloadName =
    parseFilenameFromHeader(response.headers["content-disposition"]) ??
    `screened_${fallbackFilename ?? "candidates.xlsx"}`;

  const objectUrl = window.URL.createObjectURL(response.data);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = downloadName;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(objectUrl);

  return downloadName;
}

/** Mutation hook triggering screened Excel file download. */
export function useExportResultsMutation() {
  return useMutation({
    mutationKey: [EXPORT_RESULTS_ACTION],
    mutationFn: exportResultsService,
  });
}
