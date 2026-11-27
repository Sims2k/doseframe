"use client";

import { useTranslation } from "react-i18next";
import { useLocale } from "@/components/providers";
import { Badge } from "@/components/ui/badge";
import type { VersionRef } from "@/lib/api";
import { SEPARATOR, titleParts, titleText } from "@/lib/protocol-title";
import { cn } from "@/lib/utils";

/** The protocol version as a small "V2" badge; the full wording is in the tooltip (V3-12). */
export function VersionBadge({ number, className }: { number: number; className?: string }) {
  const { t } = useTranslation();
  const hint = t("version_badge_hint", { number: String(number) });
  return (
    <Badge variant="outline" className={cn("font-mono tabular-nums", className)} title={hint} aria-label={hint}>
      {t("version_badge", { number: String(number) })}
    </Badge>
  );
}

/**
 * The standard protocol name (V3-12): drug and strength, then carrier or syringe, weight range
 * and any addition. `stacked` puts the details on a second line for the protocol picker.
 */
export function ProtocolName({
  version,
  stacked = false,
  badge = true,
  className,
}: {
  version: VersionRef;
  stacked?: boolean;
  badge?: boolean;
  className?: string;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const tt = (key: string, params?: Record<string, string>) => t(key, params);
  const hook = { "data-protocol": version.protocol_name }; // the canonical name, for tests
  if (!version.title) return <span className={className} {...hook}>{version.protocol_name}</span>;
  const { head, details } = titleParts(version.title, tt, locale);
  if (!stacked) {
    return (
      <span className={cn("inline-flex flex-wrap items-center gap-x-2 gap-y-1", className)} {...hook}>
        <span>{[head, ...details].join(SEPARATOR)}</span>
        {badge && <VersionBadge number={version.number} />}
      </span>
    );
  }
  return (
    <span className={cn("flex flex-col gap-0.5", className)} {...hook}>
      <span className="inline-flex flex-wrap items-center gap-2">
        <span>{head}</span>
        {badge && <VersionBadge number={version.number} />}
      </span>
      <span className="font-sans text-sm font-normal text-muted-foreground">{details.join(SEPARATOR)}</span>
    </span>
  );
}

/** The one-line name for labels, trace lines and copied text. */
export function useProtocolText() {
  const { t } = useTranslation();
  const locale = useLocale();
  return (version: VersionRef) => titleText(version.title, version.protocol_name, (k, p) => t(k, p), locale);
}
