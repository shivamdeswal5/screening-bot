import { cn } from "@/common/cn";
import { SCREENING_STATUS_META, type ScreeningStatus } from "@/common/screening-status.enum";

export interface StatusBadgeProps {
  status: ScreeningStatus | null | undefined;
  className?: string;
}

/** Dot-indicator status pill adhering to Obsidian Carbon semantics. */
export function StatusBadge({ status, className }: StatusBadgeProps) {
  if (!status) {
    return (
      <span
        className={cn(
          "inline-flex items-center gap-1.5 rounded border border-border bg-secondary px-2 py-0.5 text-xs font-medium text-muted-foreground",
          className
        )}
      >
        <span className="h-1.5 w-1.5 rounded-full bg-zinc-500" />
        Pending
      </span>
    );
  }

  const meta = SCREENING_STATUS_META[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded border border-border bg-secondary px-2 py-0.5 text-xs font-medium text-foreground",
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", meta.dotClass)} />
      {meta.label}
    </span>
  );
}
