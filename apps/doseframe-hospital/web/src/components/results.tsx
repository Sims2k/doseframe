"use client";

import { AlertTriangle, Ban, Info } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useLocale } from "@/components/providers";
import { Q } from "@/components/quantity";
import { Alert } from "@/components/ui/alert";
import type { Derivation, Finding, Preparation, Unavailable } from "@/lib/api";
import { localizeNumbers } from "@/lib/numbers";
import { cn } from "@/lib/utils";

/**
 * Findings say what happened and what to check. `only` limits them by severity: the result shows
 * warnings and blocks, and notes go into the details. Colour never carries meaning alone.
 */
export function Findings({
  findings,
  only,
}: {
  findings: Finding[];
  only?: Finding["severity"][];
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const shown = only ? findings.filter((f) => only.includes(f.severity)) : findings;
  if (shown.length === 0) return null;
  return (
    <ul className="flex flex-col gap-2" aria-label={t("findings.title")}>
      {shown.map((f, index) => {
        const Icon = f.severity === "block" ? Ban : f.severity === "warn" ? AlertTriangle : Info;
        const localized = Object.fromEntries(
          Object.entries(f.params).map(([k, v]) => [k, localizeNumbers(v, locale)]),
        );
        const params = { ...localized, defaultValue: localizeNumbers(f.message, locale) };
        return (
          <li key={`${f.code}-${index}`}>
            <Alert variant={f.severity}>
              <div className="flex gap-3">
                <Icon aria-hidden className="mt-0.5 size-4 shrink-0" />
                <div>
                  <span className="sr-only">{t(`severity.${f.severity}`)}: </span>
                  {t(`findings.${f.code}`, params)}
                  {f.params.justification && (
                    <span className="block text-xs opacity-75">
                      {t("findings.justification", { text: f.params.justification })}
                    </span>
                  )}
                </div>
              </div>
            </Alert>
          </li>
        );
      })}
    </ul>
  );
}

export function UnavailablePanel({ result }: { result: Unavailable }) {
  const { t, i18n } = useTranslation();
  const since = result.since ? new Date(result.since).toLocaleString(i18n.language) : null;
  return (
    <Alert variant="block" className="p-5">
      <div className="flex gap-3">
        <Ban aria-hidden className="mt-0.5 size-5 shrink-0" />
        <div className="flex flex-col gap-1">
          <strong className="text-base">
            {t(`unavailable.${result.reason}`, { defaultValue: t("unavailable.title") })}
          </strong>
          {since && <span>{t("unavailable.since", { since })}</span>}
          <span>
            {t("unavailable.fallback")}: {result.fallback_note}
          </span>
          <span className="text-xs">{t("unavailable.no_numbers")}</span>
        </div>
      </div>
    </Alert>
  );
}

/** The calculation path: every step keeps its unit, so a second person can recalculate. */
export function CalculationPath({ derivation }: { derivation: Derivation | null }) {
  const { t } = useTranslation();
  if (!derivation || derivation.steps.length === 0) return null;
  return (
    <ol className="flex flex-col gap-2 text-sm">
      {derivation.steps.map((step, index) => (
        <li key={`${step.key}-${index}`} className="grid gap-0.5 sm:grid-cols-[16rem_1fr]">
          <span className="text-muted-foreground">{t(`steps.${step.key}`)}</span>
          <span>
            {step.operation === "convert" ? (
              <>
                <Q q={step.operands[0]} digits={6} /> →{" "}
              </>
            ) : (
              <>
                <Q q={step.operands[0]} digits={6} /> {step.operation} <Q q={step.operands[1]} digits={6} /> ={" "}
              </>
            )}
            <strong>
              <Q q={step.result} digits={6} />
            </strong>
          </span>
        </li>
      ))}
    </ol>
  );
}

/** How the syringe is drawn up, as short instructions, one line each. */
export function PreparationSteps({ preparation, large }: { preparation: Preparation; large?: boolean }) {
  const { t } = useTranslation();
  return (
    <ol className={cn("flex flex-col gap-3", large && "text-lg")}>
      {preparation.steps.map((step, index) => (
        <li key={`${step.kind}-${index}`} className="flex items-baseline gap-3">
          <span className="grid size-6 shrink-0 place-items-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
            {index + 1}
          </span>
          <span>
            {step.kind === "fill_up" ? (
              <>
                {t("preparation.fill_up_to", { substance: step.substance })}{" "}
                <strong>
                  <Q q={step.total_volume} />
                </strong>{" "}
                <span className="text-muted-foreground">
                  (+<Q q={step.volume} />)
                </span>
              </>
            ) : step.kind === "draw" ? (
              <>
                <strong>
                  <Q q={step.volume} />
                </strong>{" "}
                {t("preparation.draw_from", { substance: step.substance })}
              </>
            ) : (
              <>
                {t("preparation.dilute", { substance: step.substance })}{" "}
                <strong>
                  <Q q={step.volume} />
                </strong>
                {step.concentration && (
                  <span className="text-muted-foreground">
                    {" "}
                    → <Q q={step.concentration} />
                  </span>
                )}
              </>
            )}
          </span>
        </li>
      ))}
    </ol>
  );
}

/** Secondary facts as a quiet two-column list. */
export function Facts({ rows }: { rows: [string, React.ReactNode][] }) {
  return (
    <dl className="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-[14rem_1fr]">
      {rows.map(([label, value], index) => (
        <div key={`${label}-${index}`} className="contents">
          <dt className="text-muted-foreground">{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
