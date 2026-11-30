import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors",
  {
    variants: {
      variant: {
        default:
          "border-blue-200/70 bg-blue-500/10 text-blue-700 dark:border-cyan-400/25 dark:bg-cyan-400/15 dark:text-cyan-200",
        secondary: "border-transparent bg-muted text-muted-foreground",
        purple:
          "border-indigo-200/80 bg-indigo-500/10 text-indigo-700 dark:border-violet-400/30 dark:bg-violet-500/15 dark:text-violet-200",
        success:
          "border-emerald-200/80 bg-emerald-500/10 text-emerald-700 dark:border-emerald-400/30 dark:bg-emerald-500/15 dark:text-emerald-200",
        warning:
          "border-amber-200/80 bg-amber-500/10 text-amber-800 dark:border-amber-400/30 dark:bg-amber-500/15 dark:text-amber-200",
        danger:
          "border-red-200/80 bg-red-500/10 text-red-700 dark:border-red-400/30 dark:bg-red-500/15 dark:text-red-200",
        demo:
          "border-amber-300/80 bg-amber-50/90 text-amber-900 dark:border-amber-400/30 dark:bg-amber-500/15 dark:text-amber-200",
        outline: "border-border bg-card/70 text-foreground backdrop-blur-sm",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
