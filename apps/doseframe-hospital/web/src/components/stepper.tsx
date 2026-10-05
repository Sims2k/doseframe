"use client";

import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

/** Where the person is in the flow. Only the current step's content is on the page. */
export function Stepper({ steps, current }: { steps: string[]; current: number }) {
  return (
    <ol className="flex items-center gap-2 text-sm" aria-label="steps">
      {steps.map((label, index) => {
        const done = index < current;
        const active = index === current;
        return (
          <li key={label} className="flex items-center gap-2" aria-current={active ? "step" : undefined}>
            {index > 0 && <span aria-hidden className={cn("h-px w-6 bg-border sm:w-10", done && "bg-primary")} />}
            <span
              className={cn(
                "grid size-6 place-items-center rounded-full text-xs font-semibold",
                done && "bg-primary text-primary-foreground",
                active && "bg-foreground text-background",
                !done && !active && "bg-muted text-muted-foreground",
              )}
            >
              {done ? <Check className="size-3.5" aria-hidden /> : index + 1}
            </span>
            <span className={cn("hidden sm:inline", active ? "font-semibold" : "text-muted-foreground")}>{label}</span>
          </li>
        );
      })}
    </ol>
  );
}

/** A finished step, reduced to one line with a way back. */
export function StepSummary({
  children,
  onChange,
  changeLabel,
}: {
  children: React.ReactNode;
  onChange: () => void;
  changeLabel: string;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl bg-card px-4 py-3 text-sm shadow-[0_1px_3px_rgba(16,25,24,0.06)]">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">{children}</div>
      <button type="button" onClick={onChange} className="ml-auto font-medium text-primary hover:underline">
        {changeLabel}
      </button>
    </div>
  );
}
