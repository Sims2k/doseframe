"use client";

import { useTranslation } from "react-i18next";
import { CheckIcon } from "lucide-react";
import { Hint } from "@/components/hint";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const VARIANT: Record<string, "default" | "secondary" | "warning" | "destructive" | "success" | "outline"> = {
  draft: "secondary",
  in_review: "warning",
  approved: "default",
  published: "success",
  superseded: "outline",
  withdrawn: "destructive",
};

export function StateBadge({ state }: { state: string }) {
  const { t } = useTranslation();
  return <Badge variant={VARIANT[state] ?? "secondary"}>{t(`states.${state}`)}</Badge>;
}

export const LIFECYCLE = ["draft", "in_review", "approved", "published", "superseded"] as const;

export function LifecycleLine({ state }: { state: string }) {
  const { t } = useTranslation();
  const current = LIFECYCLE.indexOf(state as (typeof LIFECYCLE)[number]);
  return (
    <div className="flex items-center gap-1">
      <ol
        className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto pb-1 text-xs [scrollbar-width:none]"
        aria-label={t("office.lifecycle")}
      >
        {LIFECYCLE.map((s, index) => {
          const done = current > index;
          const active = s === state;
          return (
            <li key={s} className="flex shrink-0 items-center gap-1" aria-current={active ? "step" : undefined}>
              {index > 0 && <span aria-hidden className={cn("h-px w-3 sm:w-5", done || active ? "bg-primary/60" : "bg-border")} />}
              <span
                className={cn(
                  "flex h-6 items-center gap-1 rounded-full px-2.5 font-medium",
                  active && "bg-primary text-primary-foreground",
                  done && "text-primary",
                  !done && !active && "text-muted-foreground",
                )}
              >
                {done && <CheckIcon aria-hidden className="size-3" />}
                {t(`states.${s}`)}
              </span>
            </li>
          );
        })}
        {state === "withdrawn" && (
          <li className="ml-2 shrink-0">
            <StateBadge state="withdrawn" />
          </li>
        )}
      </ol>
      <Hint topic="lifecycle" />
    </div>
  );
}
