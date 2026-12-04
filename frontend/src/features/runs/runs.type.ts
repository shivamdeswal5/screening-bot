import type { BatchRunStatus } from "@/common/batch-run-status.enum";

export interface BatchRun {
  id: string;
  jobId: string;
  status: BatchRunStatus;
  totalCandidates: number;
  processedCount: number;
  recommendedCount: number;
  rejectedCount: number;
  needsReviewCount: number;
  startedAt: string | null;
  completedAt: string | null;
}
