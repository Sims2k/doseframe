"use client";

import { AlertTriangle, Ban, Info } from "lucide-react";
import { useTranslation } from "react-i18next";
import { useLocale } from "@/components/providers";
import { Percent, Q } from "@/components/quantity";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import type { Derivation, Finding, Preparation, Unavailable, VersionRef } from "@/lib/api";
import { localizeNumbers } from "@/lib/numbers";

/** Each finding says what happened and what to check. Colour never carries meaning alone. */
export function Findings({ findings }: { findings: Finding[] }) {
  const { t } = useTranslation();
  const locale = useLocale();
  if (findings.length === 0) return null;
  return (
    <ul className="flex flex-col gap-2" aria-label={t("findings.title")}>
      {findings.map((f, index) => {
        const Icon = f.severity === "block" ? Ban : f.severity === "warn" ? AlertTriangle : Info;
        const localized = Object.fromEntries(
          Object.entries(f.params).map(([k, v]) => [k, localizeNumbers(v, locale)]),
        );
        const params = { ...localized, defaultValue: localizeNumbers(f.message, locale) };
        return (
          <li key={`${f.code}-${index}`}>
            <Alert variant={f.severity}>
              <div className="flex gap-3">
                <Icon aria-hidden className="mt-0.5 size-5 shrink-0" />
                <div>
                  <strong>{t(`severity.${f.severity}`)}: </strong>
                  {t(`findings.${f.code}`, params)}
                  {f.params.justification && (
                    <span className="block text-xs opacity-80">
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
    <Alert variant="block">
      <div className="flex gap-3">
        <Ban aria-hidden className="mt-0.5 size-5 shrink-0" />
        <div className="flex flex-col gap-1">
          <strong>{t(`unavailable.${result.reason}`, { defaultValue: t("unavailable.title") })}</strong>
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
    <ol className="flex flex-col gap-1.5 text-sm">
      {derivation.steps.map((step, index) => (
        <li key={`${step.key}-${index}`} className="flex flex-wrap items-baseline gap-x-2">
          <span className="min-w-56 text-muted-foreground">{t(`steps.${step.key}`)}</span>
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

export function PreparationView({ preparation }: { preparation: Preparation }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-3">
      <ol className="flex flex-col gap-2">
        {preparation.steps.map((step, index) => (
          <li key={`${step.kind}-${index}`} className="flex flex-wrap gap-x-2 rounded-md bg-muted/60 px-3 py-2">
            <span className="font-semibold">{index + 1}.</span>
            <span>
              {t(`preparation.${step.kind}`, {
                substance: step.substance,
              })}
            </span>
            <strong>
              <Q q={step.volume} />
            </strong>
            {step.amount && step.kind === "draw" && (
              <span className="text-muted-foreground">
                (= <Q q={step.amount} />)
              </span>
            )}
            {step.total_volume && step.kind === "fill_up" && (
              <span className="text-muted-foreground">
                {t("preparation.ad")} <Q q={step.total_volume} />
              </span>
            )}
            {step.concentration && (
              <span className="text-muted-foreground">
                → <Q q={step.concentration} />
              </span>
            )}
          </li>
        ))}
      </ol>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-4">
        <dt className="text-muted-foreground">{t("preparation.drug_amount")}</dt>
        <dd>
          <Q q={preparation.drug_amount} />
        </dd>
        <dt className="text-muted-foreground">{t("preparation.final_volume")}</dt>
        <dd>
          <Q q={preparation.final_volume} />
        </dd>
        <dt className="text-muted-foreground">{t("preparation.final_concentration")}</dt>
        <dd>
          <Q q={preparation.final_concentration} />
        </dd>
        <dt className="text-muted-foreground">{t("preparation.stock")}</dt>
        <dd>{preparation.stock.label}</dd>
      </dl>
      {preparation.shelf_life_note && (
        <p className="text-sm text-muted-foreground">
          {t("preparation.shelf_life")}: {preparation.shelf_life_note}
        </p>
      )}
    </div>
  );
}

/** Medication, version, weight and concentration stay in view (ST-01, UX-07). */
export function ContextBar({
  version,
  weight,
  concentration,
}: {
  version: VersionRef;
  weight?: { value: string; unit: string } | null;
  concentration?: { value: string; unit: string } | null;
}) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-1 rounded-lg border bg-primary/5 px-4 py-2 text-sm">
      <span className="font-semibold">{version.medication_name}</span>
      <span>
        {version.protocol_name} · {t("version_short", { number: version.number })}
      </span>
      <span>{t(`scheme.${version.scheme_kind}`)}</span>
      {weight && (
        <span>
          {t("weight")}: <Q q={weight} />
        </span>
      )}
      {concentration && (
        <span>
          {t("concentration")}: <Q q={concentration} />
        </span>
      )}
      {version.fictitious && <Badge variant="block">{t("fictitious")}</Badge>}
      {version.review_overdue && <Badge variant="warn">{t("review_overdue")}</Badge>}
    </div>
  );
}

export function Deviation({ value }: { value: string | null }) {
  return <Percent value={value} />;
}
