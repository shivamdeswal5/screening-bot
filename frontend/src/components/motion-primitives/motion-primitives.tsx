import { motion } from "framer-motion";
import type { ReactNode } from "react";
import { cn } from "@/common/cn";

/** Smooth page/panel entrance matching Framer Motion studio physics. */
export function SmoothEntrance({
  children,
  className,
  delay = 0,
}: {
  children: ReactNode;
  className?: string;
  delay?: number;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.28, delay, ease: [0.22, 1, 0.36, 1] }}
      className={cn(className)}
    >
      {children}
    </motion.div>
  );
}

/** Smooth slide-over drawer wrapper animated along the right edge. */
export function SlideOverPanel({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <motion.aside
      initial={{ opacity: 0, x: 28 }}
      animate={{ opacity: 1, x: 0 }}
      exit={{ opacity: 0, x: 28 }}
      transition={{ type: "spring", stiffness: 360, damping: 34 }}
      className={cn(
        "fixed inset-y-0 right-0 z-40 w-full max-w-[460px] border-l border-border bg-card shadow-2xl flex flex-col",
        className
      )}
    >
      {children}
    </motion.aside>
  );
}
