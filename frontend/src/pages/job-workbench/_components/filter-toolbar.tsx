import { motion } from "framer-motion";
import { Search } from "lucide-react";
import { cn } from "@/common/cn";
import { ScreeningStatus } from "@/common/screening-status.enum";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

export interface FilterToolbarProps {
  status: ScreeningStatus | "all";
  onStatusChange: (status: ScreeningStatus | "all") => void;
  search: string;
  onSearchChange: (value: string) => void;
  minScore: number | null;
  onMinScoreChange: (value: number | null) => void;
}

const STATUS_TABS: Array<{ value: ScreeningStatus | "all"; label: string }> = [
  { value: "all", label: "All" },
  { value: ScreeningStatus.RECOMMENDED, label: "Recommended" },
  { value: ScreeningStatus.NEEDS_REVIEW, label: "Needs review" },
  { value: ScreeningStatus.REJECTED, label: "Rejected" },
];

/** Animated segmented filter dock, search input, and minimum-score selector. */
export function FilterToolbar({
  status,
  onStatusChange,
  search,
  onSearchChange,
  minScore,
  onMinScoreChange,
}: FilterToolbarProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-3 bg-surface-elevated/60">
      <div
        role="tablist"
        aria-label="Filter candidates by status"
        className="flex flex-wrap items-center gap-1"
      >
        {STATUS_TABS.map((tab) => {
          const active = status === tab.value;
          return (
            <button
              key={tab.value}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onStatusChange(tab.value)}
              className={cn(
                "relative rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                active ? "text-foreground" : "text-muted-foreground hover:text-foreground"
              )}
            >
              {active ? (
                <motion.span
                  layoutId="workbench-status-pill"
                  transition={{ type: "spring", stiffness: 420, damping: 32 }}
                  className="absolute inset-0 rounded-md border border-border bg-card shadow-xs"
                />
              ) : null}
              <span className="relative z-10">{tab.label}</span>
            </button>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-2.5">
        <div className="relative w-56 sm:w-64">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Search name, email, or reason..."
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            className="pl-8"
          />
        </div>

        <div className="w-36">
          <Select
            value={minScore !== null ? String(minScore) : "any"}
            onValueChange={(val) => onMinScoreChange(val === "any" ? null : Number(val))}
          >
            <SelectTrigger aria-label="Minimum score filter">
              <SelectValue placeholder="Min Score" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="any">All scores</SelectItem>
              <SelectItem value="40">Score 40+</SelectItem>
              <SelectItem value="60">Score 60+</SelectItem>
              <SelectItem value="75">Score 75+</SelectItem>
              <SelectItem value="85">Score 85+</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>
    </div>
  );
}
