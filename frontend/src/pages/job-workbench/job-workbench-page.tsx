import { Download, FileSpreadsheet, Play, RotateCcw, Upload } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { toast } from "sonner";
import { BatchRunStatus } from "@/common/batch-run-status.enum";
import type { ScreeningStatus } from "@/common/screening-status.enum";
import { AppShell } from "@/components/app-shell/app-shell";
import { EmptyState } from "@/components/empty-state/empty-state";
import { SmoothEntrance } from "@/components/motion-primitives/motion-primitives";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { extractApiError } from "@/config/axios";
import type { CandidateResult } from "@/features/candidates/candidates.type";
import { useListResultsQuery } from "@/features/candidates/list-results/use-list-results";
import { useExportResultsMutation } from "@/features/jobs/export-results/use-export-results";
import { useGetJobQuery } from "@/features/jobs/get-job/use-get-job";
import { useGetRunStatusQuery } from "@/features/runs/get-run-status/use-get-run-status";
import { useStartRunMutation } from "@/features/runs/start-run/use-start-run";
import { useDebounce } from "@/hooks/use-debounce";
import { JobFormDrawer } from "@/pages/jobs/_components/job-form-drawer";
import { CandidateDrawer } from "./_components/candidate-drawer";
import { CandidateTable } from "./_components/candidate-table";
import { CompetencyStrip } from "./_components/competency-strip";
import { FilterToolbar } from "./_components/filter-toolbar";
import { ImportMappingModal } from "./_components/import-mapping-modal";
import { KpiGrid } from "./_components/kpi-grid";

/** Main HR screening workbench combining import wizard, live run polling, and candidate triage. */
export function JobWorkbenchPage() {
  const { jobId } = useParams<{ jobId: string }>();

  const [statusFilter, setStatusFilter] = useState<ScreeningStatus | "all">("all");
  const [minScore, setMinScore] = useState<number | null>(null);
  const [searchText, setSearchText] = useState("");
  const debouncedSearch = useDebounce(searchText, 250);

  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [editJobOpen, setEditJobOpen] = useState(false);

  const jobQuery = useGetJobQuery(jobId);
  const allResultsQuery = useListResultsQuery(jobId, {
    status: "all",
    minScore: null,
    search: "",
  });
  const filteredResultsQuery = useListResultsQuery(jobId, {
    status: statusFilter,
    minScore,
    search: debouncedSearch,
  });
  const runQuery = useGetRunStatusQuery(jobId, activeRunId);

  const startRunMutation = useStartRunMutation();
  const exportMutation = useExportResultsMutation();

  const allResults = allResultsQuery.data ?? [];
  const visibleResults = filteredResultsQuery.data ?? [];

  const inspectedCandidate: CandidateResult | null =
    visibleResults.find((r) => r.candidateId === selectedCandidateId) ??
    allResults.find((r) => r.candidateId === selectedCandidateId) ??
    null;

  useEffect(() => {
    if (runQuery.data?.status === BatchRunStatus.COMPLETED && activeRunId === runQuery.data.id) {
      toast.success(
        `Batch complete: ${runQuery.data.recommendedCount} recommended, ${runQuery.data.needsReviewCount} needs review`
      );
    }
  }, [
    runQuery.data?.status,
    runQuery.data?.id,
    runQuery.data?.recommendedCount,
    runQuery.data?.needsReviewCount,
    activeRunId,
  ]);

  const handleStartRun = async (resumeOnly: boolean) => {
    if (!jobId) {
      return;
    }
    try {
      const batch = await startRunMutation.mutateAsync({
        jobId,
        resumeOnly,
      });
      setActiveRunId(batch.id);
      toast.success(
        batch.totalCandidates > 0
          ? `Screening queued for ${batch.totalCandidates} candidates`
          : "No candidates matched this run mode"
      );
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  };

  const handleExport = async () => {
    if (!jobId) {
      return;
    }
    try {
      const file = await exportMutation.mutateAsync({
        jobId,
        fallbackFilename: jobQuery.data?.sourceFilename ?? undefined,
      });
      toast.success(`Downloaded ${file}`);
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  };

  const job = jobQuery.data;

  return (
    <AppShell
      breadcrumb={
        <div className="flex items-center gap-1.5 text-xs sm:text-sm">
          <Link to="/" className="text-muted-foreground hover:text-foreground transition-colors">
            Jobs
          </Link>
          <span className="text-muted-foreground">/</span>
          <span className="truncate font-semibold text-foreground">
            {job?.title ?? "Loading..."}
          </span>
        </div>
      }
      actions={
        job ? (
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" onClick={() => setImportOpen(true)}>
              <Upload className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Import Excel</span>
            </Button>

            <Button
              variant="secondary"
              size="sm"
              disabled={!job.hasSourceExcel || exportMutation.isPending}
              onClick={() => void handleExport()}
            >
              <Download className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">
                {exportMutation.isPending ? "Exporting..." : "Export .xlsx"}
              </span>
            </Button>

            {allResults.some((r) => r.status !== null) ? (
              <Button
                variant="outline"
                size="sm"
                disabled={startRunMutation.isPending}
                onClick={() => void handleStartRun(false)}
                title="Re-run screening for every imported candidate"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                <span className="hidden md:inline">Re-run All</span>
              </Button>
            ) : null}

            <Button
              size="sm"
              disabled={allResults.length === 0 || startRunMutation.isPending}
              onClick={() => void handleStartRun(true)}
            >
              <Play className="h-3.5 w-3.5" />
              <span>{startRunMutation.isPending ? "Queuing..." : "Run Screening"}</span>
            </Button>
          </div>
        ) : null
      }
    >
      {jobQuery.isLoading ? (
        <div className="mx-auto max-w-6xl space-y-4">
          <div className="h-24 animate-pulse rounded-xl border border-border bg-card/60" />
          <div className="h-72 animate-pulse rounded-xl border border-border bg-card/60" />
        </div>
      ) : jobQuery.isError || !job ? (
        <div className="mx-auto max-w-2xl py-12">
          <EmptyState
            icon={FileSpreadsheet}
            title="Job opening not found"
            description="Return to Jobs Workspace to select or create a job template."
            action={
              <Button asChild>
                <Link to="/">Back to Jobs</Link>
              </Button>
            }
          />
        </div>
      ) : (
        <SmoothEntrance className="mx-auto max-w-6xl space-y-5">
          <CompetencyStrip
            job={job}
            activeRun={runQuery.data ?? null}
            onEditCompetencies={() => setEditJobOpen(true)}
          />

          <KpiGrid
            allResults={allResults}
            activeStatus={statusFilter}
            onSelectStatus={setStatusFilter}
          />

          <Card className="overflow-hidden">
            <FilterToolbar
              status={statusFilter}
              onStatusChange={setStatusFilter}
              search={searchText}
              onSearchChange={setSearchText}
              minScore={minScore}
              onMinScoreChange={setMinScore}
            />

            {filteredResultsQuery.isLoading ? (
              <div className="p-8 text-center text-xs text-muted-foreground">
                Loading screening results...
              </div>
            ) : allResults.length === 0 ? (
              <div className="p-6">
                <EmptyState
                  icon={FileSpreadsheet}
                  title="No candidates imported yet"
                  description="Upload a campus Excel sheet, confirm the auto-detected columns, and launch screening."
                  action={
                    <Button onClick={() => setImportOpen(true)}>
                      <Upload className="h-4 w-4" />
                      Import Campus Excel
                    </Button>
                  }
                />
              </div>
            ) : visibleResults.length === 0 ? (
              <div className="p-8 text-center text-xs text-muted-foreground">
                No candidates match the active status/score/search filters.
              </div>
            ) : (
              <CandidateTable
                results={visibleResults}
                selectedCandidateId={selectedCandidateId}
                onSelectCandidate={(cand) => setSelectedCandidateId(cand.candidateId)}
              />
            )}
          </Card>
        </SmoothEntrance>
      )}

      {job ? (
        <>
          <ImportMappingModal
            open={importOpen}
            jobId={job.id}
            jobTitle={job.title}
            onClose={() => setImportOpen(false)}
            onImported={() => {
              setSelectedCandidateId(null);
            }}
          />

          <JobFormDrawer
            open={editJobOpen}
            editingJob={job}
            onClose={() => setEditJobOpen(false)}
          />
        </>
      ) : null}

      <CandidateDrawer
        candidate={inspectedCandidate}
        onClose={() => setSelectedCandidateId(null)}
      />
    </AppShell>
  );
}
