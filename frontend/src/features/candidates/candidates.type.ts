import type { ScreeningStatus } from "@/common/screening-status.enum";

export interface CandidateResult {
  candidateId: string;
  jobId: string;
  excelRowNumber: number;
  name: string | null;
  email: string | null;
  phone: string | null;
  resumeUrl: string;
  status: ScreeningStatus | null;
  failedRule: string | null;
  score: number | null;
  reason: string | null;
  missingSkills: string[];
  modelName: string | null;
  promptVersion: string | null;
  updatedAt: string | null;
}

export interface OverrideRecord {
  id: string;
  candidateId: string;
  hrUser: string;
  oldStatus: ScreeningStatus;
  newStatus: ScreeningStatus;
  note: string;
  overriddenAt: string | null;
}
