import { QueryClient } from "@tanstack/react-query";
import type { ScreeningStatus } from "@/common/screening-status.enum";

/** Centralized TanStack Query key factory for deterministic cache invalidation. */
export const queryKeys = {
  health: ["health"] as const,
  jobs: {
    all: ["jobs"] as const,
    detail: (jobId: string) => ["jobs", jobId] as const,
  },
  runs: {
    detail: (batchRunId: string) => ["runs", batchRunId] as const,
  },
  candidates: {
    results: (
      jobId: string,
      filters?: {
        status?: ScreeningStatus | "all";
        minScore?: number | null;
        search?: string;
      }
    ) => ["candidates", "results", jobId, filters ?? {}] as const,
    resultsBase: (jobId: string) => ["candidates", "results", jobId] as const,
    overrides: (candidateId: string) => ["candidates", "overrides", candidateId] as const,
  },
  columnMappings: {
    all: ["column-mappings"] as const,
  },
};

/** Default QueryClient tuned for live screening workbench workflows. */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});
