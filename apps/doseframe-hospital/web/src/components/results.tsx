"use client";

import { AlertTriangle, Ban, ChevronDownIcon, Info } from "lucide-react";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Hint } from "@/components/hint";
import { useLocale } from "@/components/providers";
import { Q } from "@/components/quantity";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import type { Derivation, Finding, Preparation, Quantity, Unavailable, UsualRange } from "@/lib/api";
import { formatDateTime } from "@/lib/dates";
import { formatDecimal, formatQuantity, type Locale, localizeNumbers, localizeParams } from "@/lib/numbers";
import { cn } from "@/lib/utils";

const ALERT = { block: "destructive", warn: "warning", info: "default" } as const;

type T = (key: string, options?: Record<string, string>) => string;

/** A finding in the person's language, its numbers in the language's notation. */
export function findingText(finding: Finding, t: T, locale: Locale, scope?: "single" | "option"): string {
  const params = localizeParams(finding.params, locale);
  const general = t(`findings.${finding.code}`, {
    ...params,
    defaultValue: localizeNumbers(finding.message, locale),
  });
  if (!scope) return general;
  // A divided dose has no pump: its own wording, where one exists, replaces the general text.
  const single = t(`findings_single.${finding.code}`, { ...params, defaultValue: general });
  // One drawable option of several: say why this option is unavailable, not what to do instead,
  // because a neighbouring option may still be usable.
  return scope === "option" ? t(`findings_option.${finding.code}`, { ...params, defaultValue: single }) : single;
}

/**
 * Findings say what happened and what to check. `only` limits them by severity: the result shows
 * warnings and blocks, and notes go into the details. Colour never carries meaning alone.
 */
export function Findings({
  findings,
  only,
  scope,
}: {
  findings: Finding[];
  only?: Finding["severity"][];
  scope?: "single" | "option";
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const shown = only ? findings.filter((f) => only.includes(f.severity)) : findings;
  if (shown.length === 0) return null;
  return (
    <ul className="flex flex-col gap-2" aria-label={t("findings.title")}>
      {shown.map((f, index) => {
        const Icon = f.severity === "block" ? Ban : f.severity === "warn" ? AlertTriangle : Info;
        return (
          <li key={`${f.code}-${index}`}>
            <Alert variant={ALERT[f.severity]}>
              <Icon aria-hidden />
              <AlertDescription>
                <span>
                  <span className="sr-only">{t(`severity.${f.severity}`)}: </span>
                  {findingText(f, t, locale, scope)}
                  {f.severity !== "info" && (
                    <Hint topic={f.severity === "block" ? "unit_block" : "limits"} className="-my-1 ml-1 print:hidden" />
                  )}
                </span>
                {f.params.justification && (
                  <span className="text-xs opacity-75">
                    {t("findings.justification", { text: f.params.justification })}
                  </span>
                )}
              </AlertDescription>
            </Alert>
          </li>
        );
      })}
    </ul>
  );
}

export function UnavailablePanel({ result }: { result: Unavailable }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const since = result.since ? formatDateTime(result.since, locale) : null;
  return (
    <Alert variant="destructive">
      <Ban aria-hidden />
      <AlertTitle>{t(`unavailable.${result.reason}`, { defaultValue: t("unavailable.title") })}</AlertTitle>
      <AlertDescription>
        {since && <span>{t("unavailable.since", { since })}</span>}
        <span>
          {t("unavailable.fallback")}: {result.fallback_note}
        </span>
        <span className="text-xs">{t("unavailable.no_numbers")}</span>
      </AlertDescription>
    </Alert>
  );
}

/** One operand of a step; a plain count (unit "1") is followed by what it counts. */
function Operand({ q }: { q: Quantity }) {
  const { t } = useTranslation();
  const locale = useLocale();
  if (q.unit !== "1") return <Q q={q} digits={6} />;
  return (
    <span className="whitespace-nowrap">
      <span className="font-mono tabular-nums">{formatDecimal(q.value, locale, 6)}</span> {t("path.administrations")}
    </span>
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
                <Operand q={step.operands[0]} /> →{" "}
              </>
            ) : (
              <>
                <Operand q={step.operands[0]} /> {step.operation} <Operand q={step.operands[1]} /> ={" "}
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
          <span className="grid size-6 shrink-0 place-items-center rounded-full bg-accent font-mono text-xs font-semibold text-accent-foreground">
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

/** The fill-up step: which diluent and how much of it. */
function diluent(preparation: Preparation) {
  return preparation.steps.find((s) => s.kind === "fill_up") ?? null;
}

/**
 * The six preparation values (AT-24): product and strength, amount, draw volume, diluent and
 * fill-up volume, final volume, final concentration.
 */
export function PreparationFacts({ preparation }: { preparation: Preparation }) {
  const { t } = useTranslation();
  const fill = diluent(preparation);
  const rows: [string, React.ReactNode, string?][] = [
    [
      t("prepare.product"),
      <>
        {preparation.stock.label} · <Q q={preparation.stock.strength} />
      </>,
    ],
    [t("prepare.amount"), <Q key="a" q={preparation.drug_amount} />],
    [t("prepare.draw"), <Q key="d" q={preparation.drawn_volume} />, "draw-volume"],
    [
      t("prepare.diluent"),
      fill ? (
        <>
          {fill.substance} · <Q q={fill.volume} />
        </>
      ) : (
        "—"
      ),
    ],
    [t("preparation.final_volume"), <Q key="v" q={preparation.final_volume} />],
    [t("preparation.final_concentration"), <Q key="c" q={preparation.final_concentration} />],
  ];
  return (
    <dl className="grid grid-cols-[minmax(8rem,auto)_1fr] gap-x-6 gap-y-2 text-lg">
      {rows.map(([label, value, testId]) => (
        <div key={label} className="contents">
          <dt className="text-base text-muted-foreground">{label}</dt>
          <dd data-testid={testId}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** The six preparation values as plain lines, in the order of the screen. */
export function preparationFactLines(preparation: Preparation, t: T, locale: Locale): string[] {
  const q = (value: Quantity | null) => formatQuantity(value, locale);
  const fill = diluent(preparation);
  return [
    `${t("prepare.product")}: ${preparation.stock.label} · ${q(preparation.stock.strength)}`,
    `${t("prepare.amount")}: ${q(preparation.drug_amount)}`,
    `${t("prepare.draw")}: ${q(preparation.drawn_volume)}`,
    `${t("prepare.diluent")}: ${fill ? `${fill.substance} · ${q(fill.volume)}` : "—"}`,
    `${t("preparation.final_volume")}: ${q(preparation.final_volume)}`,
    `${t("preparation.final_concentration")}: ${q(preparation.final_concentration)}`,
  ];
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

/**
 * The preparation as plain lines, the same order and wording as on screen, for copying the result
 * to the person doing the cross-check.
 */
export function preparationLines(
  preparation: Preparation,
  t: T,
  locale: Locale,
): string[] {
  const q = (value: Quantity | null) => formatQuantity(value, locale);
  return preparation.steps.map((step, index) => {
    const text =
      step.kind === "fill_up"
        ? `${t("preparation.fill_up_to", { substance: step.substance })} ${q(step.total_volume)} (+${q(step.volume)})`
        : step.kind === "draw"
          ? `${q(step.volume)} ${t("preparation.draw_from", { substance: step.substance })}`
          : `${t("preparation.dilute", { substance: step.substance })} ${q(step.volume)}${step.concentration ? ` → ${q(step.concentration)}` : ""}`;
    return `${index + 1}. ${text}`;
  });
}

/** "0,01–1 µg/kg/min"; both units are named if they differ. */
export function usualRangeText(range: UsualRange, locale: Locale): string {
  return range.lower.unit === range.upper.unit
    ? `${formatDecimal(range.lower.value, locale)}–${formatQuantity(range.upper, locale)}`
    : `${formatQuantity(range.lower, locale)}–${formatQuantity(range.upper, locale)}`;
}

/**
 * The folded "Details" of a result. The version trace and notes inside appear only here, in the
 * copy and on paper (V2-08); print always shows this part.
 */
export function DetailsFold({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const id = useId();
  return (
    <div className="rounded-xl border bg-card px-5">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between py-4 text-left text-sm font-medium hover:underline focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none print:hidden"
      >
        {t("result.details_title")}
        <ChevronDownIcon
          aria-hidden
          className={cn("size-4 text-muted-foreground transition-transform", open && "rotate-180")}
        />
      </button>
      <div id={id} className={cn("flex-col gap-4 pb-4 print:flex print:pt-4", open ? "flex" : "hidden")}>
        {children}
      </div>
    </div>
  );
}
