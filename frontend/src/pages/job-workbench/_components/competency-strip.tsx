import { CheckCircle2, FileSpreadsheet, Pencil } from "lucide-react";
import { BatchRunStatus } from "@/common/batch-run-status.enum";
import { cn } from "@/common/cn";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { JobTemplate } from "@/features/jobs/jobs.type";
import type { BatchRun } from "@/features/runs/runs.type";

export interface CompetencyStripProps {
  job: JobTemplate;
  activeRun: BatchRun | null;
  onEditCompetencies: () => void;
}

/** Header card showing active job competencies, attached Excel file, and live batch progress. */
export function CompetencyStrip({ job, activeRun, onEditCompetencies }: CompetencyStripProps) {
  const total = activeRun?.totalCandidates ?? 0;
  const processed = activeRun?.processedCount ?? 0;
  const pct = total > 0 ? Math.round((processed / total) * 100) : 0;

  const recWidth = total > 0 ? ((activeRun?.recommendedCount ?? 0) / total) * 100 : 0;
  const reviewWidth = total > 0 ? ((activeRun?.needsReviewCount ?? 0) / total) * 100 : 0;
  const rejWidth = total > 0 ? ((activeRun?.rejectedCount ?? 0) / total) * 100 : 0;

  return (
    <Card className="p-4 space-y-3.5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="mr-1 text-xs font-medium text-muted-foreground">Must-Have:</span>
            {job.mustHaveCompetencies.length > 0 ? (
              job.mustHaveCompetencies.map((skill) => (
                <Badge key={skill} variant="default">
                  {skill}
                </Badge>
              ))
            ) : (
              <span className="text-xs text-muted-foreground">No hard skill rules</span>
            )}
          </div>

          {job.niceToHaveCompetencies.length > 0 ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-xs font-medium text-muted-foreground">Nice-to-Have:</span>
              {job.niceToHaveCompetencies.map((skill) => (
                <Badge key={skill} variant="cobalt" className="font-mono text-[11px]">
                  {skill}
                </Badge>
              ))}
            </div>
          ) : null}
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <div className="flex items-center gap-1.5 rounded-md border border-border bg-background px-2.5 py-1 text-xs">
            <FileSpreadsheet className="h-3.5 w-3.5 text-muted-foreground" />
            <span className="font-mono text-[11px] text-muted-foreground">
              {job.hasSourceExcel
                ? (job.sourceFilename ?? "Source workbook linked")
                : "No Excel imported"}
            </span>
          </div>
          <Button variant="ghost" size="sm" onClick={onEditCompetencies} className="text-xs">
            <Pencil className="h-3 w-3" />
            Edit Rules
          </Button>
        </div>
      </div>

      {activeRun ? (
        <div className="border-t border-border/70 pt-3 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-2">
              {activeRun.status === BatchRunStatus.COMPLETED ? (
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
              ) : (
                <span className="h-2 w-2 rounded-full bg-blue-500 animate-pulse" />
              )}
              <span className="font-medium text-foreground">
                {activeRun.status === BatchRunStatus.COMPLETED
                  ? "Batch screening completed"
                  : "Batch screening in progress"}
              </span>
            </div>
            <div className="flex items-center gap-3 font-mono text-[11px] text-muted-foreground tabular-nums">
              <span className="text-emerald-500">Recommended {activeRun.recommendedCount}</span>
              <span className="text-amber-500">Needs review {activeRun.needsReviewCount}</span>
              <span className="text-rose-500">Rejected {activeRun.rejectedCount}</span>
              <span className="font-semibold text-foreground">
                {processed} / {total} ({pct}%)
              </span>
            </div>
          </div>

          <div className="flex h-1.5 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
            <div
              className="h-full bg-emerald-500 transition-all duration-300"
              style={{ width: `${recWidth}%` }}
            />
            <div
              className="h-full bg-amber-500 transition-all duration-300"
              style={{ width: `${reviewWidth}%` }}
            />
            <div
              className={cn("h-full bg-rose-500 transition-all duration-300")}
              style={{ width: `${rejWidth}%` }}
            />
          </div>
        </div>
      ) : null}
    </Card>
  );
}
