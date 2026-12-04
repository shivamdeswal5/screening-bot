import { motion } from "framer-motion";
import { ArrowRight, FileSpreadsheet, Pencil, Trash2 } from "lucide-react";
import { Link } from "react-router-dom";
import { formatTimestamp } from "@/common/format-date";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { JobTemplate } from "@/features/jobs/jobs.type";

export interface JobCardProps {
  job: JobTemplate;
  index: number;
  onEdit: (job: JobTemplate) => void;
  onDelete: (job: JobTemplate) => void;
}

/** Bento job opening card displaying stack-agnostic competencies and workbook state. */
export function JobCard({ job, index, onEdit, onDelete }: JobCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{
        duration: 0.24,
        delay: Math.min(index * 0.04, 0.2),
        ease: [0.22, 1, 0.36, 1],
      }}
    >
      <Card className="flex h-full flex-col justify-between p-5 transition-colors hover:border-zinc-500/50">
        <div className="space-y-4">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <h3 className="truncate text-[15px] font-semibold tracking-tight text-foreground">
                {job.title}
              </h3>
              <p className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                Created {formatTimestamp(job.createdAt)}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-1">
              <Button
                variant="ghost"
                size="icon"
                onClick={() => onEdit(job)}
                title="Edit job template"
                aria-label={`Edit ${job.title}`}
              >
                <Pencil className="h-3.5 w-3.5" />
              </Button>
              <Button
                variant="ghost"
                size="icon"
                onClick={() => onDelete(job)}
                title="Delete job"
                aria-label={`Delete ${job.title}`}
                className="hover:text-rose-500"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>

          <div className="space-y-2.5">
            <div>
              <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                Must-Have Competencies ({job.mustHaveCompetencies.length})
              </div>
              <div className="flex flex-wrap gap-1.5">
                {job.mustHaveCompetencies.length > 0 ? (
                  job.mustHaveCompetencies.map((skill) => (
                    <Badge key={skill} variant="default">
                      {skill}
                    </Badge>
                  ))
                ) : (
                  <span className="text-xs text-muted-foreground">None configured</span>
                )}
              </div>
            </div>

            {job.niceToHaveCompetencies.length > 0 ? (
              <div>
                <div className="mb-1.5 text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
                  Nice-to-Have Stack
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {job.niceToHaveCompetencies.map((skill) => (
                    <Badge key={skill} variant="cobalt" className="font-mono text-[11px]">
                      {skill}
                    </Badge>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        </div>

        <div className="mt-5 flex items-center justify-between gap-2 border-t border-border/70 pt-3.5">
          <div className="flex min-w-0 items-center gap-1.5 text-xs">
            <FileSpreadsheet className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
            <span className="truncate font-mono text-[11px] text-muted-foreground">
              {job.hasSourceExcel
                ? (job.sourceFilename ?? "Workbook attached")
                : "No workbook uploaded"}
            </span>
          </div>

          <Button asChild size="sm" variant={job.hasSourceExcel ? "secondary" : "default"}>
            <Link to={`/jobs/${job.id}`}>
              <span>{job.hasSourceExcel ? "Open Workbench" : "Upload & Screen"}</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </Button>
        </div>
      </Card>
    </motion.div>
  );
}
