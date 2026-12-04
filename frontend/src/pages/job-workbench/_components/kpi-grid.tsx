import { Users } from "lucide-react";
import { cn } from "@/common/cn";
import { ScreeningStatus } from "@/common/screening-status.enum";
import { Card } from "@/components/ui/card";
import type { CandidateResult } from "@/features/candidates/candidates.type";

export interface KpiGridProps {
  allResults: CandidateResult[];
  activeStatus: ScreeningStatus | "all";
  onSelectStatus: (status: ScreeningStatus | "all") => void;
}

/** Clickable four-card bento summary of screening pipeline outcomes. */
export function KpiGrid({ allResults, activeStatus, onSelectStatus }: KpiGridProps) {
  const total = allResults.length;
  const recommended = allResults.filter((r) => r.status === ScreeningStatus.RECOMMENDED).length;
  const needsReview = allResults.filter((r) => r.status === ScreeningStatus.NEEDS_REVIEW).length;
  const rejected = allResults.filter((r) => r.status === ScreeningStatus.REJECTED).length;

  const cards: Array<{
    key: ScreeningStatus | "all";
    label: string;
    count: number;
    pct: number;
    dotClass: string;
    barClass: string;
    accentTextClass: string;
  }> = [
    {
      key: "all",
      label: "Total Candidates",
      count: total,
      pct: total > 0 ? 100 : 0,
      dotClass: "",
      barClass: "bg-zinc-500",
      accentTextClass: "text-muted-foreground",
    },
    {
      key: ScreeningStatus.RECOMMENDED,
      label: "Recommended",
      count: recommended,
      pct: total > 0 ? Math.round((recommended / total) * 100) : 0,
      dotClass: "bg-emerald-500",
      barClass: "bg-emerald-500",
      accentTextClass: "text-emerald-500",
    },
    {
      key: ScreeningStatus.NEEDS_REVIEW,
      label: "Needs Review",
      count: needsReview,
      pct: total > 0 ? Math.round((needsReview / total) * 100) : 0,
      dotClass: "bg-amber-500",
      barClass: "bg-amber-500",
      accentTextClass: "text-amber-500",
    },
    {
      key: ScreeningStatus.REJECTED,
      label: "Rejected",
      count: rejected,
      pct: total > 0 ? Math.round((rejected / total) * 100) : 0,
      dotClass: "bg-rose-500",
      barClass: "bg-rose-500",
      accentTextClass: "text-rose-500",
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {cards.map((card) => {
        const selected = activeStatus === card.key;
        return (
          <button
            key={card.key}
            type="button"
            onClick={() => onSelectStatus(selected && card.key !== "all" ? "all" : card.key)}
            className="text-left cursor-pointer"
          >
            <Card
              className={cn(
                "p-4 transition-all hover:border-zinc-500/50",
                selected && "border-blue-500/60 ring-1 ring-blue-500/20"
              )}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">{card.label}</span>
                {card.dotClass ? (
                  <span className={cn("h-2 w-2 rounded-full", card.dotClass)} />
                ) : (
                  <Users className="h-3.5 w-3.5 text-muted-foreground" />
                )}
              </div>

              <div className="mt-2.5 flex items-baseline justify-between">
                <span className="font-mono text-2xl font-semibold tracking-tight text-foreground tabular-nums">
                  {card.count}
                </span>
                <span className={cn("font-mono text-xs tabular-nums", card.accentTextClass)}>
                  {card.pct}%
                </span>
              </div>

              <div className="mt-3 h-1 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                <div
                  className={cn("h-full transition-all duration-300", card.barClass)}
                  style={{ width: `${card.pct}%` }}
                />
              </div>
            </Card>
          </button>
        );
      })}
    </div>
  );
}
