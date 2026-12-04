import { type VariantProps, cva } from "class-variance-authority";
import type { HTMLAttributes } from "react";
import { cn } from "@/common/cn";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-xs font-medium border transition-colors",
  {
    variants: {
      variant: {
        default: "border-border bg-secondary text-foreground",
        muted: "border-border/80 bg-muted text-muted-foreground",
        cobalt: "border-blue-500/30 bg-blue-500/10 text-blue-600 dark:text-blue-400",
        emerald: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
        amber: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300",
        rose: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

/** Compact hairline-bordered metadata badge. */
export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
