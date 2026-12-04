/** Candidate screening outcome values emitted by the FastAPI domain layer. */
export enum ScreeningStatus {
  RECOMMENDED = "recommended",
  REJECTED = "rejected",
  NEEDS_REVIEW = "needs_review",
}

export interface ScreeningStatusMeta {
  label: string;
  dotClass: string;
  textClass: string;
  barClass: string;
  badgeClass: string;
}

export const SCREENING_STATUS_META: Record<ScreeningStatus, ScreeningStatusMeta> = {
  [ScreeningStatus.RECOMMENDED]: {
    label: "Recommended",
    dotClass: "bg-emerald-500",
    textClass: "text-emerald-500 dark:text-emerald-400",
    barClass: "bg-emerald-500",
    badgeClass: "border-emerald-500/25 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  },
  [ScreeningStatus.NEEDS_REVIEW]: {
    label: "Needs review",
    dotClass: "bg-amber-500",
    textClass: "text-amber-600 dark:text-amber-400",
    barClass: "bg-amber-500",
    badgeClass: "border-amber-500/25 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  },
  [ScreeningStatus.REJECTED]: {
    label: "Rejected",
    dotClass: "bg-rose-500",
    textClass: "text-rose-600 dark:text-rose-400",
    barClass: "bg-rose-500",
    badgeClass: "border-rose-500/25 bg-rose-500/10 text-rose-700 dark:text-rose-300",
  },
};
