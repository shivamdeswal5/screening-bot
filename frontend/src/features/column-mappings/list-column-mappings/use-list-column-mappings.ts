import { useQuery } from "@tanstack/react-query";
import type { ColumnField } from "@/common/column-field.enum";
import { apiClient } from "@/config/axios";
import { queryKeys } from "@/config/query-client";

export const LIST_COLUMN_MAPPINGS_ACTION = "columnMappings/listAll";

export interface ColumnMappingTemplate {
  id: string;
  layoutSignature: string;
  name: string | null;
  sheetName: string | null;
  headerRowIndex: number;
  mapping: Partial<Record<ColumnField, string>>;
}

/** Fetch all saved Excel column mapping templates for the active tenant. */
export async function listColumnMappingsService(): Promise<ColumnMappingTemplate[]> {
  const { data } = await apiClient.get<ColumnMappingTemplate[]>("/column-mappings");
  return data;
}

/** Query hook listing saved campus spreadsheet layout templates. */
export function useListColumnMappingsQuery() {
  return useQuery({
    queryKey: queryKeys.columnMappings.all,
    queryFn: listColumnMappingsService,
  });
}
