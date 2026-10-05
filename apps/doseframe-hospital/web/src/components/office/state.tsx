"use client";

import { useTranslation } from "react-i18next";
import { Badge } from "@/components/ui/badge";

const VARIANT: Record<string, "default" | "muted" | "warn" | "block" | "ok" | "outline"> = {
  draft: "muted",
  in_review: "warn",
  approved: "default",
  published: "ok",
  superseded: "outline",
  withdrawn: "block",
};

export function StateBadge({ state }: { state: string }) {
  const { t } = useTranslation();
  return <Badge variant={VARIANT[state] ?? "muted"}>{t(`states.${state}`)}</Badge>;
}

export const LIFECYCLE = ["draft", "in_review", "approved", "published", "superseded"] as const;

export function LifecycleLine({ state }: { state: string }) {
  const { t } = useTranslation();
  return (
    <ol className="flex flex-wrap items-center gap-1 text-xs" aria-label={t("office.lifecycle")}>
      {LIFECYCLE.map((s, index) => (
        <li key={s} className="flex items-center gap-1">
          {index > 0 && <span aria-hidden>→</span>}
          <span
            aria-current={s === state ? "step" : undefined}
            className={s === state ? "rounded bg-primary px-2 py-0.5 font-semibold text-primary-foreground" : "px-2"}
          >
            {t(`states.${s}`)}
          </span>
        </li>
      ))}
      {state === "withdrawn" && (
        <li className="ml-2">
          <StateBadge state="withdrawn" />
        </li>
      )}
    </ol>
  );
}
