import { cn } from "@/common/cn";

export interface ScoreMeterProps {
  score: number | null | undefined;
  className?: string;
}

/** Compact 0-100 tabular match score bar with semantic fill coloring. */
export function ScoreMeter({ score, className }: ScoreMeterProps) {
  if (score === null || score === undefined) {
    return <span className="font-mono text-xs text-muted-foreground tabular-nums">—</span>;
  }

  const bounded = Math.max(0, Math.min(100, score));
  const fillClass =
    bounded >= 75 ? "bg-emerald-500" : bounded >= 50 ? "bg-amber-500" : "bg-rose-500";

  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
        <div
          className={cn("h-full rounded-full transition-all duration-300", fillClass)}
          style={{ width: `${bounded}%` }}
        />
      </div>
      <span className="w-12 text-right font-mono text-xs font-medium text-foreground tabular-nums">
        {bounded}/100
      </span>
    </div>
  );
}
