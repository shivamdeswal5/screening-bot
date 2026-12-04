import { zodResolver } from "@hookform/resolvers/zod";
import { AnimatePresence } from "framer-motion";
import { AlertTriangle, ExternalLink, History, Quote, X } from "lucide-react";
import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import { formatTimestamp } from "@/common/format-date";
import { SCREENING_STATUS_META, ScreeningStatus } from "@/common/screening-status.enum";
import { SlideOverPanel } from "@/components/motion-primitives/motion-primitives";
import { ScoreMeter } from "@/components/score-meter/score-meter";
import { StatusBadge } from "@/components/status-badge/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { extractApiError } from "@/config/axios";
import type { CandidateResult } from "@/features/candidates/candidates.type";
import { useListOverridesQuery } from "@/features/candidates/list-overrides/use-list-overrides";
import { useOverrideCandidateMutation } from "@/features/candidates/override-candidate/use-override-candidate";

const overrideSchema = z.object({
  newStatus: z.nativeEnum(ScreeningStatus),
  note: z.string().trim().min(1, "An audit note is required for manual HR overrides.").max(2000),
});

type OverrideFormValues = z.infer<typeof overrideSchema>;

export interface CandidateDrawerProps {
  candidate: CandidateResult | null;
  onClose: () => void;
}

/** Right slide-over drawer displaying verified quote reasons, HR override controls, and audit history. */
export function CandidateDrawer({ candidate, onClose }: CandidateDrawerProps) {
  const overridesQuery = useListOverridesQuery(candidate?.candidateId);
  const overrideMutation = useOverrideCandidateMutation();

  const form = useForm<OverrideFormValues>({
    resolver: zodResolver(overrideSchema),
    defaultValues: {
      newStatus: candidate?.status ?? ScreeningStatus.NEEDS_REVIEW,
      note: "",
    },
  });

  useEffect(() => {
    if (candidate) {
      form.reset({
        newStatus: candidate.status ?? ScreeningStatus.NEEDS_REVIEW,
        note: "",
      });
    }
  }, [candidate, form]);

  const handleSubmit = form.handleSubmit(async (values) => {
    if (!candidate) {
      return;
    }
    try {
      await overrideMutation.mutateAsync({
        jobId: candidate.jobId,
        candidateId: candidate.candidateId,
        newStatus: values.newStatus,
        note: values.note,
      });
      toast.success("HR override saved to audit log");
      form.setValue("note", "");
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  });

  return (
    <AnimatePresence>
      {candidate ? (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="fixed inset-0 bg-black/60 backdrop-blur-[2px]" onClick={onClose} />
          <SlideOverPanel className="z-10">
            {/* Header */}
            <div className="flex items-start justify-between gap-3 border-b border-border px-5 py-4">
              <div className="min-w-0 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="truncate text-base font-semibold tracking-tight text-foreground">
                    {candidate.name ?? "Unnamed Candidate"}
                  </h2>
                  <span className="font-mono text-xs text-muted-foreground">
                    Row #{candidate.excelRowNumber}
                  </span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={candidate.status} />
                  {candidate.resumeUrl ? (
                    <a
                      href={candidate.resumeUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1 font-mono text-[11px] text-blue-500 hover:underline"
                    >
                      Open Resume Link
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : null}
                </div>
              </div>

              <Button
                variant="ghost"
                size="icon"
                onClick={onClose}
                aria-label="Close candidate drawer"
              >
                <X className="h-4 w-4" />
              </Button>
            </div>

            {/* Body */}
            <div className="flex-1 overflow-y-auto p-5 space-y-5">
              {/* Score & Contact */}
              <div className="rounded-lg border border-border bg-secondary/40 p-3.5 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-muted-foreground">ATS Match Score</span>
                  <ScoreMeter score={candidate.score} className="w-40" />
                </div>
                <Separator />
                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div>
                    <span className="block text-[11px] text-muted-foreground">Email</span>
                    <span className="font-mono text-foreground break-all">
                      {candidate.email ?? "—"}
                    </span>
                  </div>
                  <div>
                    <span className="block text-[11px] text-muted-foreground">Phone</span>
                    <span className="font-mono text-foreground">{candidate.phone ?? "—"}</span>
                  </div>
                </div>
                {candidate.modelName ? (
                  <div className="flex items-center justify-between pt-1 font-mono text-[11px] text-muted-foreground">
                    <span>Model: {candidate.modelName}</span>
                    {candidate.promptVersion ? (
                      <span>Prompt: {candidate.promptVersion}</span>
                    ) : null}
                  </div>
                ) : null}
              </div>

              {/* Failed Rule Card */}
              {candidate.failedRule ? (
                <div className="rounded-lg border border-rose-500/30 bg-rose-500/8 p-3.5 space-y-1.5">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-rose-500">
                    <AlertTriangle className="h-3.5 w-3.5" />
                    <span>Hard Rule Triggered: {candidate.failedRule}</span>
                  </div>
                  {candidate.reason ? (
                    <p className="text-xs text-foreground/90 leading-relaxed">{candidate.reason}</p>
                  ) : null}
                </div>
              ) : null}

              {/* Verified Quote / Screening Reason */}
              {!candidate.failedRule && candidate.reason ? (
                <div className="rounded-lg border border-border bg-background p-3.5 space-y-2">
                  <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                    <Quote className="h-3.5 w-3.5 text-blue-500" />
                    <span>Verified Screening Reason & Quotes</span>
                  </div>
                  <blockquote className="border-l-2 border-blue-500 pl-3 text-xs leading-relaxed text-foreground whitespace-pre-wrap">
                    {candidate.reason}
                  </blockquote>
                </div>
              ) : null}

              {/* Missing Skills */}
              {candidate.missingSkills.length > 0 ? (
                <div className="space-y-2">
                  <span className="text-xs font-medium text-muted-foreground">
                    Missing Competencies / Stack Skills
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {candidate.missingSkills.map((skill) => (
                      <Badge key={skill} variant="rose" className="font-mono text-[11px]">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                </div>
              ) : null}

              <Separator />

              {/* HR Manual Override Form */}
              <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-foreground">
                    HR Manual Status Override
                  </h3>
                  <p className="mt-0.5 text-[11px] text-muted-foreground">
                    Every human override is appended to an immutable audit log.
                  </p>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="override-status-select">New Status</Label>
                  <Controller
                    control={form.control}
                    name="newStatus"
                    render={({ field }) => (
                      <Select value={field.value} onValueChange={field.onChange}>
                        <SelectTrigger id="override-status-select">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {Object.values(ScreeningStatus).map((statusVal) => (
                            <SelectItem key={statusVal} value={statusVal}>
                              {SCREENING_STATUS_META[statusVal].label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    )}
                  />
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="override-note-input">Audit Note</Label>
                  <Textarea
                    id="override-note-input"
                    placeholder="Explain why HR is changing this candidate's status..."
                    {...form.register("note")}
                  />
                  {form.formState.errors.note ? (
                    <p className="text-xs text-rose-500">{form.formState.errors.note.message}</p>
                  ) : null}
                </div>

                <Button type="submit" className="w-full" disabled={overrideMutation.isPending}>
                  {overrideMutation.isPending ? "Saving Override..." : "Save HR Override"}
                </Button>
              </form>

              <Separator />

              {/* Audit Trail */}
              <div className="space-y-3">
                <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-foreground">
                  <History className="h-3.5 w-3.5 text-muted-foreground" />
                  <span>Override Audit Log</span>
                </div>

                {overridesQuery.isLoading ? (
                  <p className="text-xs text-muted-foreground">Loading audit history...</p>
                ) : (overridesQuery.data?.length ?? 0) === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No manual HR overrides recorded yet.
                  </p>
                ) : (
                  <div className="space-y-3 border-l border-border pl-3.5">
                    {overridesQuery.data?.map((entry) => (
                      <div key={entry.id} className="relative space-y-1">
                        <span className="absolute -left-[18px] top-1.5 h-2 w-2 rounded-full bg-blue-500" />
                        <div className="flex items-center justify-between gap-2 text-xs">
                          <span className="font-medium text-foreground">
                            {SCREENING_STATUS_META[entry.oldStatus].label} →{" "}
                            {SCREENING_STATUS_META[entry.newStatus].label}
                          </span>
                          <span className="font-mono text-[11px] text-muted-foreground">
                            {formatTimestamp(entry.overriddenAt)}
                          </span>
                        </div>
                        <p className="text-xs text-muted-foreground">{entry.note}</p>
                        <div className="font-mono text-[10px] text-muted-foreground">
                          By {entry.hrUser}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </SlideOverPanel>
        </div>
      ) : null}
    </AnimatePresence>
  );
}
