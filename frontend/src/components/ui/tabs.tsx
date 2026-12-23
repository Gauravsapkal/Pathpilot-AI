import * as React from "react";

import { cn } from "@/lib/utils";

export interface TabItem {
  id: string;
  label: string;
  count?: number;
}

interface TabsProps {
  items: TabItem[];
  value: string;
  onValueChange: (id: string) => void;
  className?: string;
}

export function Tabs({ items, value, onValueChange, className }: TabsProps) {
  const handleKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (event.key === "ArrowRight") {
      event.preventDefault();
      const next = items[(index + 1) % items.length];
      onValueChange(next.id);
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      const prev = items[(index - 1 + items.length) % items.length];
      onValueChange(prev.id);
    }
  };

  return (
    <div
      role="tablist"
      className={cn(
        "glass-surface inline-flex max-w-full flex-wrap items-center gap-1 rounded-2xl border p-1 shadow-sm",
        className
      )}
    >
      {items.map((item, idx) => {
        const active = item.id === value;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onValueChange(item.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-medium transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:px-3.5 sm:py-1.5 sm:text-sm",
              active
                ? "bg-card text-foreground shadow-soft ring-1 ring-border/70"
                : "text-muted-foreground hover:bg-card/50 hover:text-foreground"
            )}
          >
            <span>{item.label}</span>
            {typeof item.count === "number" ? (
              <span
                className={cn(
                  "rounded-full px-1.5 py-0.5 text-[11px] font-semibold",
                  active
                    ? "bg-indigo-50 text-indigo-700 dark:bg-cyan-400/15 dark:text-cyan-200"
                    : "bg-background text-muted-foreground"
                )}
              >
                {item.count}
              </span>
            ) : null}
          </button>
        );
      })}
    </div>
  );
}
