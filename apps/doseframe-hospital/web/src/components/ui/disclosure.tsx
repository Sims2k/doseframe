import { ChevronDown } from "lucide-react";
import type * as React from "react";
import { cn } from "@/lib/utils";

/** A fold-out section: secondary information stays one click away instead of on the page. */
export function Disclosure({
  title,
  hint,
  children,
  className,
  defaultOpen,
}: {
  title: React.ReactNode;
  hint?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  defaultOpen?: boolean;
}) {
  return (
    <details className={cn("group rounded-xl border border-border/70 bg-card", className)} open={defaultOpen}>
      <summary className="flex cursor-pointer items-center gap-3 rounded-xl px-4 py-3 hover:bg-muted/60">
        <span className="font-medium">{title}</span>
        {hint && <span className="hidden text-sm text-muted-foreground sm:inline">{hint}</span>}
        <ChevronDown aria-hidden className="ml-auto size-4 text-muted-foreground transition-transform group-open:rotate-180" />
      </summary>
      <div className="border-t border-border/70 px-4 py-4">{children}</div>
    </details>
  );
}
