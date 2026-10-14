"use client";

import { Check } from "lucide-react";
import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Kbd } from "@/components/ui/kbd";
import { cn } from "@/lib/utils";

/** Where the person is in the flow. Only the current step's content is on the page. */
export function Stepper({ steps, current, label }: { steps: string[]; current: number; label: string }) {
  return (
    <ol className="flex items-center gap-1.5" aria-label={label}>
      {steps.map((name, index) => {
        const done = index < current;
        const active = index === current;
        return (
          <li key={name} className="flex items-center gap-1.5" aria-current={active ? "step" : undefined}>
            {index > 0 && <span aria-hidden className={cn("h-px w-4 bg-border sm:w-6", done && "bg-primary/60")} />}
            <span
              className={cn(
                "flex h-7 items-center gap-1.5 rounded-full text-xs font-medium",
                active ? "bg-primary px-3 text-primary-foreground" : "px-1",
                done && "text-primary",
                !done && !active && "text-muted-foreground",
              )}
            >
              {done ? <Check aria-hidden className="size-3.5" /> : <span className="font-mono">{index + 1}</span>}
              <span className={cn(active ? "inline" : "hidden sm:inline")}>{name}</span>
            </span>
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
    <div className="flex items-start gap-3 border-y border-dashed py-3 text-sm">
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-2.5 gap-y-1">{children}</div>
      <button type="button" onClick={onChange} className="shrink-0 font-medium text-primary underline-offset-4 hover:underline print:hidden">
        {changeLabel}
      </button>
    </div>
  );
}

/** Esc steps back one step, unless a menu, popover or dialog is open (that one closes first). */
export function useEscapeBack(onBack: (() => void) | null) {
  useEffect(() => {
    if (!onBack) return;
    const handler = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      if (document.querySelector("[data-radix-popper-content-wrapper], [role=dialog], [role=menu]")) return;
      onBack();
    };
    document.addEventListener("keydown", handler);
    return () => document.removeEventListener("keydown", handler);
  }, [onBack]);
}

/** A quiet reminder of the keys, for desk computers only. */
export function KeyHints({ back }: { back: boolean }) {
  const { t } = useTranslation();
  return (
    <p className="hidden items-center gap-3 text-xs text-muted-foreground md:flex print:hidden" aria-hidden>
      <span className="flex items-center gap-1.5">
        <Kbd>↵</Kbd> {t("flow.keys_next")}
      </span>
      {back && (
        <span className="flex items-center gap-1.5">
          <Kbd>Esc</Kbd> {t("flow.keys_back")}
        </span>
      )}
    </p>
  );
}
