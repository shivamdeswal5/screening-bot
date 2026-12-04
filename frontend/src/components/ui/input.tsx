import type { InputHTMLAttributes } from "react";
import { cn } from "@/common/cn";

export type InputProps = InputHTMLAttributes<HTMLInputElement>;

/** Crisp single-line text input with electric cobalt focus ring. */
export function Input({ className, type, ...props }: InputProps) {
  return (
    <input
      type={type}
      className={cn(
        "flex h-8 w-full rounded-md border border-input bg-background px-3 py-1.5 text-[13px] text-foreground placeholder:text-muted-foreground/70 transition-colors focus-visible:outline-none focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring/20 disabled:cursor-not-allowed disabled:opacity-50",
        className
      )}
      {...props}
    />
  );
}
