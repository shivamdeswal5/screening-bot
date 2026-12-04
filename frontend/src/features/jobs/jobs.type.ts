import type { ColumnField } from "@/common/column-field.enum";

export interface JobTemplate {
  id: string;
  title: string;
  mustHaveCompetencies: string[];
  niceToHaveCompetencies: string[];
  hasSourceExcel: boolean;
  sourceFilename: string | null;
  createdAt: string | null;
}

export interface MappingPreview {
  sheetNames: string[];
  selectedSheet: string;
  headerRowIndex: number;
  headers: string[];
  sampleRows: Array<Record<string, string>>;
  layoutSignature: string;
  suggestedMapping: Partial<Record<ColumnField, string>>;
  unmappedHeaders: string[];
  missingRequired: ColumnField[];
  savedMappingApplied: boolean;
  savedMappingName: string | null;
}

export interface ImportCandidatesResult {
  jobId: string;
  importedCount: number;
  layoutSignature: string;
  mappingSaved: boolean;
}
