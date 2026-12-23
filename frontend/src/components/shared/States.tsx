import { AlertTriangle, Inbox, RefreshCw } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";

interface EmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
  icon?: React.ReactNode;
}

export function EmptyState({
  title,
  description,
  actionLabel,
  onAction,
  icon,
}: EmptyStateProps) {
  return (
    <Card className="border-dashed">
      <CardContent className="flex flex-col items-center justify-center px-4 py-8 text-center sm:px-6 sm:py-12">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-secondary text-indigo-700 dark:text-cyan-300">
          {icon ?? <Inbox className="h-6 w-6" aria-hidden="true" />}
        </div>
        <h3 className="text-base font-semibold text-foreground">{title}</h3>
        <p className="mt-1 max-w-md text-sm text-muted-foreground">{description}</p>
        {actionLabel && onAction ? (
          <Button type="button" variant="outline" className="mt-4" onClick={onAction}>
            {actionLabel}
          </Button>
        ) : null}
      </CardContent>
    </Card>
  );
}

export function LoadingState({ rows = 3 }: { rows?: number }) {
  return (
    <Card>
      <CardContent className="space-y-4 p-4 sm:p-5 lg:p-6" aria-busy="true" aria-label="Loading content">
        <Skeleton className="h-5 w-1/3" />
        {Array.from({ length: rows }).map((_, index) => (
          <div key={index} className="space-y-2">
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-4/5" />
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

interface ErrorStateProps {
  title?: string;
  description: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = "Unable to load data",
  description,
  onRetry,
}: ErrorStateProps) {
  return (
    <Card className="border-red-200 bg-red-50/50 dark:border-red-500/30 dark:bg-red-500/10">
      <CardContent className="flex flex-col items-center justify-center px-6 py-10 text-center">
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-300">
          <AlertTriangle className="h-5 w-5" aria-hidden="true" />
        </div>
        <h3 className="text-base font-semibold text-red-950 dark:text-red-200">{title}</h3>
        <p className="mt-1 max-w-md text-sm text-red-800 dark:text-red-300">{description}</p>
        {onRetry ? (
          <Button type="button" variant="outline" className="mt-4" onClick={onRetry}>
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Try Again
          </Button>
        ) : null}
      </CardContent>
    </Card>
  );
}
