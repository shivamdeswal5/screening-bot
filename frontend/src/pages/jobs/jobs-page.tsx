import { Briefcase, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { AppShell } from "@/components/app-shell/app-shell";
import { EmptyState } from "@/components/empty-state/empty-state";
import { SmoothEntrance } from "@/components/motion-primitives/motion-primitives";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { extractApiError } from "@/config/axios";
import { useDeleteJobMutation } from "@/features/jobs/delete-job/use-delete-job";
import type { JobTemplate } from "@/features/jobs/jobs.type";
import { useListJobsQuery } from "@/features/jobs/list-jobs/use-list-jobs";
import { JobCard } from "./_components/job-card";
import { JobFormDrawer } from "./_components/job-form-drawer";

/** Landing workspace listing job screening templates and launching screening drives. */
export function JobsPage() {
  const navigate = useNavigate();
  const jobsQuery = useListJobsQuery();
  const deleteMutation = useDeleteJobMutation();

  const [search, setSearch] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [editingJob, setEditingJob] = useState<JobTemplate | null>(null);
  const [deletingJob, setDeletingJob] = useState<JobTemplate | null>(null);

  const filteredJobs = useMemo(() => {
    const items = jobsQuery.data ?? [];
    const q = search.trim().toLowerCase();
    if (!q) {
      return items;
    }
    return items.filter(
      (job) =>
        job.title.toLowerCase().includes(q) ||
        job.mustHaveCompetencies.some((c) => c.toLowerCase().includes(q)) ||
        job.niceToHaveCompetencies.some((c) => c.toLowerCase().includes(q))
    );
  }, [jobsQuery.data, search]);

  const handleConfirmDelete = async () => {
    if (!deletingJob) {
      return;
    }
    try {
      await deleteMutation.mutateAsync(deletingJob.id);
      toast.success(`Deleted "${deletingJob.title}"`);
      setDeletingJob(null);
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  };

  return (
    <AppShell
      breadcrumb={<span className="font-semibold text-foreground">Jobs Workspace</span>}
      actions={
        <Button
          onClick={() => {
            setEditingJob(null);
            setDrawerOpen(true);
          }}
        >
          <Plus className="h-4 w-4" />
          New Job Template
        </Button>
      }
    >
      <SmoothEntrance className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">
              Hiring Openings & Screening Templates
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Define stack-agnostic hard rules, upload campus Excel sheets, and review quote-backed
              rankings.
            </p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
            <Input
              placeholder="Filter openings or skills..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-8"
            />
          </div>
        </div>

        {jobsQuery.isLoading ? (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="h-56 animate-pulse rounded-xl border border-border bg-card/60"
              />
            ))}
          </div>
        ) : jobsQuery.isError ? (
          <EmptyState
            icon={Briefcase}
            title="Could not load job openings"
            description={extractApiError(jobsQuery.error).message}
            action={
              <Button variant="secondary" onClick={() => void jobsQuery.refetch()}>
                Retry
              </Button>
            }
          />
        ) : filteredJobs.length === 0 ? (
          <EmptyState
            icon={Briefcase}
            title={search ? "No openings match your filter" : "No job templates created yet"}
            description={
              search
                ? "Try clearing your search filter or create a new job template."
                : "Create your first job opening with must-have competencies to upload a campus Excel sheet."
            }
            action={
              <Button
                onClick={() => {
                  setEditingJob(null);
                  setDrawerOpen(true);
                }}
              >
                <Plus className="h-4 w-4" />
                Create Job Template
              </Button>
            }
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
            {filteredJobs.map((job, idx) => (
              <JobCard
                key={job.id}
                job={job}
                index={idx}
                onEdit={(selected) => {
                  setEditingJob(selected);
                  setDrawerOpen(true);
                }}
                onDelete={(selected) => setDeletingJob(selected)}
              />
            ))}
          </div>
        )}
      </SmoothEntrance>

      <JobFormDrawer
        open={drawerOpen}
        editingJob={editingJob}
        onClose={() => setDrawerOpen(false)}
        onSaved={(saved) => {
          if (!editingJob) {
            void navigate(`/jobs/${saved.id}`);
          }
        }}
      />

      <Dialog
        open={Boolean(deletingJob)}
        onOpenChange={(open) => {
          if (!open) setDeletingJob(null);
        }}
      >
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>Delete Job Opening</DialogTitle>
            <DialogDescription>
              This permanently removes{" "}
              <span className="font-medium text-foreground">{deletingJob?.title}</span>, its
              imported candidates, screening results, override logs, and uploaded Excel workbook.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDeletingJob(null)}>
              Cancel
            </Button>
            <Button
              variant="destructive"
              disabled={deleteMutation.isPending}
              onClick={() => void handleConfirmDelete()}
            >
              {deleteMutation.isPending ? "Deleting..." : "Delete Job"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}
