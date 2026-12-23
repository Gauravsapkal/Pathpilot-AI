import { Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/badge";

interface DemoBannerProps {
  title?: string;
  description?: string;
}

export function DemoBanner({
  title = "Demo Preview Data",
  description = "This Phase 2 interface uses clearly labelled sample data for visual design verification. Live database profiles, assessments, and job feeds connect in Phases 3–7.",
}: DemoBannerProps) {
  return (
    <div
      role="status"
      className="flex flex-col gap-2 rounded-xl border border-amber-200/90 bg-amber-50/80 px-4 py-3 text-sm text-amber-950 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-200 sm:flex-row sm:items-center sm:justify-between"
    >
      <div className="flex items-start gap-2.5">
        <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-amber-700 dark:text-amber-300" aria-hidden="true" />
        <p className="leading-relaxed">
          <span className="font-semibold">{title}:</span> {description}
        </p>
      </div>
      <Badge variant="demo" className="w-fit shrink-0">
        Phase 2 UI Preview
      </Badge>
    </div>
  );
}
