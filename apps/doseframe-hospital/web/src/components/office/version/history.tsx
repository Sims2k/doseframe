"use client";

import { useTranslation } from "react-i18next";
import type { Detail } from "@/components/office/version/types";
import { useLocale } from "@/components/providers";
import { formatDateTime } from "@/lib/dates";
import { cn } from "@/lib/utils";

/** The lifecycle events, newest first. */
export function History({ events }: { events: Detail["events"] }) {
  const { t } = useTranslation();
  const locale = useLocale();
  return (
    <ol className="relative ml-1 flex flex-col gap-5 border-l pl-6">
      {[...events].reverse().map((e, index) => (
        <li key={`${e.kind}-${e.at}-${index}`} className="relative">
          <span
            aria-hidden
            className={cn(
              "absolute top-1.5 -left-[29px] size-2.5 rounded-full ring-4 ring-background",
              index === 0 ? "bg-primary" : "bg-muted-foreground/40",
            )}
          />
          <div className="flex flex-wrap items-baseline gap-x-2">
            <span className="font-medium">{t(`events.${e.kind}`)}</span>
            {e.actor && <span className="text-sm text-muted-foreground">{e.actor}</span>}
          </div>
          <time className="text-xs text-muted-foreground" dateTime={e.at}>
            {formatDateTime(e.at, locale)}
          </time>
          {e.reason && <p className="mt-1 text-sm">{e.reason}</p>}
          {e.fallback_note && (
            <p className="mt-1 text-sm text-muted-foreground">
              {t("office.fallback")}: {e.fallback_note}
            </p>
          )}
        </li>
      ))}
    </ol>
  );
}
