import { zodResolver } from "@hookform/resolvers/zod";
import { AnimatePresence } from "framer-motion";
import { Plus, X } from "lucide-react";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";
import {
  SUGGESTED_MUST_HAVE_COMPETENCIES,
  SUGGESTED_NICE_TO_HAVE_SKILLS,
} from "@/common/built-in-competencies";
import { cn } from "@/common/cn";
import { SlideOverPanel } from "@/components/motion-primitives/motion-primitives";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { extractApiError } from "@/config/axios";
import { useCreateJobMutation } from "@/features/jobs/create-job/use-create-job";
import type { JobTemplate } from "@/features/jobs/jobs.type";
import { useUpdateJobMutation } from "@/features/jobs/update-job/use-update-job";

const jobTemplateSchema = z.object({
  title: z.string().trim().min(1, "Job title is required").max(200),
  mustHaveCompetencies: z.array(z.string().trim().min(1)),
  niceToHaveCompetencies: z.array(z.string().trim().min(1)),
});

type JobTemplateFormValues = z.infer<typeof jobTemplateSchema>;

export interface JobFormDrawerProps {
  open: boolean;
  editingJob: JobTemplate | null;
  onClose: () => void;
  onSaved?: (job: JobTemplate) => void;
}

/** Slide-over drawer for creating or updating stack-agnostic job templates. */
export function JobFormDrawer({ open, editingJob, onClose, onSaved }: JobFormDrawerProps) {
  const createMutation = useCreateJobMutation();
  const updateMutation = useUpdateJobMutation();

  const [customMustHave, setCustomMustHave] = useState("");
  const [customNiceToHave, setCustomNiceToHave] = useState("");

  const form = useForm<JobTemplateFormValues>({
    resolver: zodResolver(jobTemplateSchema),
    defaultValues: {
      title: "",
      mustHaveCompetencies: [
        "One backend language",
        "Any backend framework",
        "SQL or database basics",
        "REST APIs",
        "Git",
      ],
      niceToHaveCompetencies: ["Node.js", "Express", "MongoDB"],
    },
  });

  useEffect(() => {
    if (!open) {
      return;
    }
    if (editingJob) {
      form.reset({
        title: editingJob.title,
        mustHaveCompetencies: [...editingJob.mustHaveCompetencies],
        niceToHaveCompetencies: [...editingJob.niceToHaveCompetencies],
      });
    } else {
      form.reset({
        title: "",
        mustHaveCompetencies: [
          "One backend language",
          "Any backend framework",
          "SQL or database basics",
          "REST APIs",
          "Git",
        ],
        niceToHaveCompetencies: ["Node.js", "Express", "MongoDB"],
      });
    }
    setCustomMustHave("");
    setCustomNiceToHave("");
  }, [open, editingJob, form]);

  const mustHaveList = form.watch("mustHaveCompetencies");
  const niceToHaveList = form.watch("niceToHaveCompetencies");

  const toggleItem = (field: "mustHaveCompetencies" | "niceToHaveCompetencies", item: string) => {
    const current = form.getValues(field);
    const exists = current.includes(item);
    form.setValue(field, exists ? current.filter((v) => v !== item) : [...current, item], {
      shouldDirty: true,
    });
  };

  const addCustomItem = (
    field: "mustHaveCompetencies" | "niceToHaveCompetencies",
    raw: string,
    clear: () => void
  ) => {
    const clean = raw.trim();
    if (!clean) {
      return;
    }
    const current = form.getValues(field);
    if (!current.includes(clean)) {
      form.setValue(field, [...current, clean], { shouldDirty: true });
    }
    clear();
  };

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      const saved = editingJob
        ? await updateMutation.mutateAsync({
            jobId: editingJob.id,
            payload: values,
          })
        : await createMutation.mutateAsync(values);
      toast.success(editingJob ? "Job template updated" : "Job template created");
      onSaved?.(saved);
      onClose();
    } catch (err) {
      toast.error(extractApiError(err).message);
    }
  });

  const isSubmitting = createMutation.isPending || updateMutation.isPending;

  return (
    <AnimatePresence>
      {open ? (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="fixed inset-0 bg-black/65 backdrop-blur-[2px]" onClick={onClose} />
          <SlideOverPanel className="z-10 max-w-md">
            <div className="flex items-center justify-between border-b border-border px-5 py-4">
              <div>
                <h2 className="text-base font-semibold tracking-tight text-foreground">
                  {editingJob ? "Edit Job Template" : "New Job Template"}
                </h2>
                <p className="mt-0.5 text-xs text-muted-foreground">
                  Configure stack-agnostic must-haves and optional bonus skills.
                </p>
              </div>
              <Button variant="ghost" size="icon" onClick={onClose} aria-label="Close drawer">
                <X className="h-4 w-4" />
              </Button>
            </div>

            <form
              onSubmit={(e) => void onSubmit(e)}
              className="flex flex-1 flex-col justify-between overflow-y-auto p-5 space-y-6"
            >
              <div className="space-y-5">
                <div className="space-y-1.5">
                  <Label htmlFor="job-title-input">Job Opening Title</Label>
                  <Input
                    id="job-title-input"
                    placeholder="e.g. Campus Drive — Backend Intern"
                    {...form.register("title")}
                  />
                  {form.formState.errors.title ? (
                    <p className="text-xs text-rose-500">{form.formState.errors.title.message}</p>
                  ) : null}
                </div>

                {/* Must-Have Competencies */}
                <div className="space-y-2.5">
                  <div>
                    <Label>Must-Have Competencies (Hard Rule #5)</Label>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      Missing any selected competency triggers auto-reject with the named missing
                      skill.
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {SUGGESTED_MUST_HAVE_COMPETENCIES.map((skill) => {
                      const active = mustHaveList.includes(skill);
                      return (
                        <button
                          key={skill}
                          type="button"
                          onClick={() => toggleItem("mustHaveCompetencies", skill)}
                          className={cn(
                            "rounded-md border px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer",
                            active
                              ? "border-blue-500/60 bg-blue-500/15 text-blue-600 dark:text-blue-300"
                              : "border-border bg-secondary text-muted-foreground hover:text-foreground"
                          )}
                        >
                          {skill}
                        </button>
                      );
                    })}
                  </div>

                  {mustHaveList.filter((s) => !SUGGESTED_MUST_HAVE_COMPETENCIES.includes(s))
                    .length > 0 ? (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {mustHaveList
                        .filter((s) => !SUGGESTED_MUST_HAVE_COMPETENCIES.includes(s))
                        .map((skill) => (
                          <Badge key={skill} variant="cobalt">
                            <span>{skill}</span>
                            <button
                              type="button"
                              onClick={() => toggleItem("mustHaveCompetencies", skill)}
                              aria-label={`Remove ${skill}`}
                              className="ml-0.5 hover:text-foreground cursor-pointer"
                            >
                              <X className="h-3 w-3" />
                            </button>
                          </Badge>
                        ))}
                    </div>
                  ) : null}

                  <div className="flex gap-2">
                    <Input
                      placeholder="Add custom must-have skill..."
                      value={customMustHave}
                      onChange={(e) => setCustomMustHave(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          addCustomItem("mustHaveCompetencies", customMustHave, () =>
                            setCustomMustHave("")
                          );
                        }
                      }}
                    />
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() =>
                        addCustomItem("mustHaveCompetencies", customMustHave, () =>
                          setCustomMustHave("")
                        )
                      }
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Add
                    </Button>
                  </div>
                </div>

                {/* Nice-to-Have Stack */}
                <div className="space-y-2.5">
                  <div>
                    <Label>Nice-to-Have Stack (Bonus Score Only)</Label>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      Weighted by LLM ranking only — never causes rejection.
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {SUGGESTED_NICE_TO_HAVE_SKILLS.map((skill) => {
                      const active = niceToHaveList.includes(skill);
                      return (
                        <button
                          key={skill}
                          type="button"
                          onClick={() => toggleItem("niceToHaveCompetencies", skill)}
                          className={cn(
                            "rounded-md border px-2 py-0.5 font-mono text-[11px] transition-colors cursor-pointer",
                            active
                              ? "border-blue-500/60 bg-blue-500/15 text-blue-600 dark:text-blue-300"
                              : "border-border bg-secondary text-muted-foreground hover:text-foreground"
                          )}
                        >
                          {skill}
                        </button>
                      );
                    })}
                  </div>

                  {niceToHaveList.filter((s) => !SUGGESTED_NICE_TO_HAVE_SKILLS.includes(s)).length >
                  0 ? (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {niceToHaveList
                        .filter((s) => !SUGGESTED_NICE_TO_HAVE_SKILLS.includes(s))
                        .map((skill) => (
                          <Badge key={skill} variant="cobalt" className="font-mono text-[11px]">
                            <span>{skill}</span>
                            <button
                              type="button"
                              onClick={() => toggleItem("niceToHaveCompetencies", skill)}
                              aria-label={`Remove ${skill}`}
                              className="ml-0.5 cursor-pointer"
                            >
                              <X className="h-3 w-3" />
                            </button>
                          </Badge>
                        ))}
                    </div>
                  ) : null}

                  <div className="flex gap-2">
                    <Input
                      placeholder="Add custom nice-to-have tag..."
                      value={customNiceToHave}
                      onChange={(e) => setCustomNiceToHave(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter") {
                          e.preventDefault();
                          addCustomItem("niceToHaveCompetencies", customNiceToHave, () =>
                            setCustomNiceToHave("")
                          );
                        }
                      }}
                    />
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() =>
                        addCustomItem("niceToHaveCompetencies", customNiceToHave, () =>
                          setCustomNiceToHave("")
                        )
                      }
                    >
                      <Plus className="h-3.5 w-3.5" />
                      Add
                    </Button>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
                <Button type="button" variant="outline" onClick={onClose}>
                  Cancel
                </Button>
                <Button type="submit" disabled={isSubmitting}>
                  {isSubmitting ? "Saving..." : editingJob ? "Save Changes" : "Create Job Template"}
                </Button>
              </div>
            </form>
          </SlideOverPanel>
        </div>
      ) : null}
    </AnimatePresence>
  );
}
