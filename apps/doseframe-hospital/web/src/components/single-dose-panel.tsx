"use client";

import { CopyIcon, PrinterIcon, RotateCcwIcon } from "lucide-react";
import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { ErrorAlert } from "@/components/error-alert";
import { BlockedCard, FlowSummary, type Patient } from "@/components/flows/steps";
import { Hint } from "@/components/hint";
import { useLocale } from "@/components/providers";
import { Q, QuantityField } from "@/components/quantity";
import {
  CalculationPath,
  DetailsFold,
  Facts,
  findingText,
  Findings,
  UnavailablePanel,
  usualRangeText,
} from "@/components/results";
import { PrintSyringeLabel } from "@/components/syringe-label";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import type { DoseOption, Match, Quantity, SingleDoseOk, SingleDoseResponse } from "@/lib/api";
import { titleText } from "@/lib/protocol-title";
import { formatDecimal, formatPercent, formatQuantity, type Locale } from "@/lib/numbers";
import { useLiveResult } from "@/lib/use-live-result";

type SingleDoseBody = {
  version_id: string;
  weight: Quantity;
  daily_dose: Quantity;
  stock_label: string | null;
};

type DrawableResult = SingleDoseOk & {
  rounded: Quantity;
  rounded_volume: Quantity;
  deviation_pct: string | null;
  diluent: string | null;
};

function drawnResult(result: SingleDoseOk | null, option?: DoseOption): DrawableResult | null {
  if (!result || !option?.amount || !option.preparation) return null;
  return {
    ...result,
    rounded: option.amount,
    rounded_volume: option.volume,
    deviation_pct: option.deviation_pct,
    diluent: option.preparation.diluent ?? null,
    findings: [...result.findings, ...option.findings.filter((f) => !result.findings.some(
      (existing) => existing.code === f.code && existing.message === f.message,
    ))],
  };
}

type T = (key: string, options?: Record<string, string>) => string;

/**
 * The divided daily dose: one administration, rounded to what the syringe can draw. Every number
 * comes from the reply that belongs to the inputs on screen now; an earlier reply is shown only
 * while the new one is calculated, muted and never printed or copied (V2-20).
 */
export function SingleDosePanel({
  patient, match, onNew, initialDose, onDose, onWeight,
}: {
  patient: Patient;
  match: Match;
  onNew: () => void;
  initialDose: Quantity | null;
  onDose: (dose: Quantity | null) => void;
  onWeight: (weight: Quantity | null) => void;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const stockId = useId();
  const version = match.version;
  const stocks = version.stock_solutions;
  const weightUnits = { default: match.units.weight[0] ?? "kg", usual: match.units.weight.slice(1), more: [] };

  const [weight, setWeight] = useState<string | null>(patient.weight.value);
  const [weightUnit, setWeightUnit] = useState(patient.weight.unit);
  const [dose, setDose] = useState<string | null>(initialDose?.value ?? null);
  const [doseUnit, setDoseUnit] = useState(initialDose?.unit ?? match.units.dose.default);
  const [stock, setStock] = useState(stocks[0]?.label ?? "");
  const [choice, setChoice] = useState<{ result: SingleDoseOk; index: number } | null>(null);

  const body: SingleDoseBody | null =
    weight && dose
      ? {
          version_id: version.version_id,
          weight: { value: weight, unit: weightUnit },
          daily_dose: { value: dose, unit: doseUnit },
          stock_label: stock || null,
        }
      : null;
  const live = useLiveResult<SingleDoseBody, SingleDoseResponse>("/single-dose-calculations", body);
  const ok = live.current?.status === "ok" ? live.current : null;
  const previous = live.pending && live.previous?.status === "ok" ? live.previous : null;
  const selected = ok?.offers_choice && choice?.result === ok ? choice.index : null;
  const drawable = drawnResult(ok, ok?.offers_choice
    ? (selected === null ? undefined : ok.options[selected])
    : ok?.options[0]);
  const previousDraw = previous && !previous.offers_choice ? drawnResult(previous, previous.options[0]) : null;

  return (
    <div className="flex flex-col gap-6">
      <FlowSummary
        patient={patient}
        match={match}
        weight={weight ? { value: weight, unit: weightUnit } : null}
        onChange={onNew}
      />

      <div className="grid gap-6 sm:grid-cols-2">
        <QuantityField
          label={t("prepare.weight")}
          name="weight"
          unit={weightUnit}
          units={weightUnits}
          onUnit={(unit) => {
            setChoice(null);
            setWeightUnit(unit);
            onWeight(weight ? { value: weight, unit } : null);
          }}
          conversion={ok?.weight_kg ?? null}
          initial={formatDecimal(patient.weight.value, locale, 34)}
          onValue={(value) => {
            setChoice(null);
            setWeight(value);
            onWeight(value ? { value, unit: weightUnit } : null);
          }}
        />
        {stocks.length > 1 && (
          <Field>
            <div className="flex items-center gap-1">
              <FieldLabel htmlFor={stockId}>{t("prepare.stock")}</FieldLabel>
              <Hint topic="stock" />
            </div>
            <select
              id={stockId}
              value={stock}
              onChange={(event) => {
                setChoice(null);
                setStock(event.target.value);
              }}
              className="h-11 rounded-md border border-input bg-card px-3 text-base shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
            >
              {stocks.map((s) => (
                <option key={s.label} value={s.label}>
                  {s.label}
                </option>
              ))}
            </select>
          </Field>
        )}
        <div className="sm:col-span-2">
          <QuantityField
            label={t("single.daily_dose")}
            name="daily_dose"
            size="lg"
            autoFocus
            initial={initialDose ? formatDecimal(initialDose.value, locale, 34) : ""}
            unit={doseUnit}
            units={match.units.dose}
            onUnit={(unit) => {
              setChoice(null);
              setDoseUnit(unit);
              onDose(dose ? { value: dose, unit } : null);
            }}
            conversion={ok?.daily_dose ?? null}
            hintHelp="usual_range"
            hint={ok?.usual_range ? t("prepare.usual", { range: usualRangeText(ok.usual_range, locale) }) : undefined}
            onValue={(value) => {
              setChoice(null);
              setDose(value);
              onDose(value ? { value, unit: doseUnit } : null);
            }}
          />
        </div>
      </div>

      <div className="flex flex-col gap-4" aria-live="polite">
        {ok ? (
          <div data-current="true" className="flex flex-col gap-4">
            {ok.offers_choice && (
              <section className="flex flex-col gap-2 print:hidden">
                <h2 className="text-lg font-semibold">{t("single.choices")}</h2>
                <p className="text-sm text-muted-foreground">
                  {t("single.exact_amount", { amount: formatQuantity(ok.exact.value, locale) })}
                </p>
                <div className="grid gap-3 sm:grid-cols-2">
                  {ok.options.map((option, index) => (
                    <div key={option.volume.value} className="flex flex-col gap-2">
                      <Button
                        variant={selected === index ? "default" : "outline"}
                        aria-pressed={selected === index}
                        disabled={!option.preparation}
                        className="h-auto flex-wrap whitespace-normal py-3"
                        onClick={() => setChoice({ result: ok, index })}
                      >
                        {option.amount && <Q q={option.amount} digits={12} />}
                        <Q q={option.volume} digits={12} />
                        {option.deviation_pct !== null && formatPercent(option.deviation_pct, locale, 1)}
                        {option.delivered_daily_dose && (
                          <span className="w-full text-xs font-normal opacity-80">
                            {t("single.delivered_daily", { dose: formatQuantity(option.delivered_daily_dose, locale) })}
                          </span>
                        )}
                      </Button>
                      <Findings findings={option.findings} only={["block", "warn"]} scope="option" />
                    </div>
                  ))}
                </div>
              </section>
            )}
            {drawable && <MainAnswer result={drawable} />}
            {drawable?.offers_choice && <p className="print-only">{t("single.chosen_by")} __________</p>}
            <Findings findings={ok.findings} only={["block", "warn"]} scope="single" />
            {drawable?.offers_choice && (
              <div className="print-only">
                <Findings findings={drawable.options[selected ?? 0].findings} only={["block", "warn"]} scope="single" />
              </div>
            )}
            <div className={drawable ? undefined : "print:hidden"}><Details result={ok} /></div>
          </div>
        ) : live.current?.status === "blocked" ? (
          <>
            <BlockedCard findings={live.current.findings} scope="single" />
            {live.current.option_findings?.map((findings, index) => (
              <section key={index} className="flex flex-col gap-1">
                <h3 className="font-medium">{t("single.option", { number: String(index + 1) })}</h3>
                <Findings findings={findings} only={["block", "warn"]} scope="single" />
              </section>
            ))}
            {live.current.fallback_note && (
              <p className="text-sm">{t("unavailable.fallback")}: {live.current.fallback_note}</p>
            )}
          </>
        ) : live.current?.status === "unavailable" ? (
          <div data-testid="unavailable">
            <UnavailablePanel result={live.current} />
          </div>
        ) : live.error ? (
          <ErrorAlert code={live.error} />
        ) : previous ? (
          <div
            data-current="false"
            role="group"
            aria-label={t("prepare.previous")}
            className="flex flex-col gap-2 opacity-50"
          >
            <p className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
              <Spinner aria-hidden />
              {t("prepare.previous")} · {t("prepare.calculating")}
            </p>
            {previousDraw && <MainAnswer result={previousDraw} />}
          </div>
        ) : live.pending ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Spinner aria-hidden />
            {t("prepare.calculating")}
          </p>
        ) : null}
        {!drawable && <p className="print-only text-lg font-medium">{t("prepare.no_current")}</p>}
      </div>

      <div className="flex flex-wrap items-center gap-2 print:hidden">
        <div className="flex gap-1 sm:ml-auto">
          <Button variant="ghost" size="lg" disabled={!drawable} onClick={() => drawable && copyResult(drawable, t, locale)}>
            <CopyIcon />
            {t("result.copy")}
          </Button>
          <PrintSyringeLabel data={drawable ? {
            kind: "single_dose",
            drug: drawable.version.medication_name,
            protocol: titleText(drawable.version.title, drawable.version.protocol_name, t, locale),
            concentration: drawable.stock.strength,
            diluent: drawable.diluent,
            amount: drawable.rounded,
            volume: drawable.rounded_volume,
          } : null} />
          <Button variant="ghost" size="lg" disabled={!drawable} onClick={() => window.print()}>
            <PrinterIcon />
            {t("result.print")}
          </Button>
        </div>
      </div>
      <div className="print:hidden">
        <Button variant="secondary" size="lg" onClick={onNew}>
          <RotateCcwIcon />
          {t("new_calculation")}
        </Button>
      </div>
    </div>
  );
}

/** The exact amount and how far rounding moved it, as one plain line. */
function exactLine(r: DrawableResult, t: T, locale: Locale): string {
  return t("single.exact", {
    exact: formatQuantity(r.exact.value, locale),
    deviation: r.deviation_pct === null ? "—" : formatPercent(r.deviation_pct, locale, 1),
  });
}

function drawLine(r: DrawableResult, t: T, locale: Locale): string {
  return t("single.draw", { volume: formatQuantity(r.rounded_volume, locale), stock: r.stock.label });
}

/** The rounded dose to give, with what to draw up and how far rounding moved it. */
function MainAnswer({ result }: { result: DrawableResult }) {
  const { t } = useTranslation();
  const locale = useLocale();
  return (
    <Card className="gap-0 overflow-hidden py-0">
      <div className="bg-primary px-6 py-6 text-primary-foreground sm:px-8">
        <div className="flex items-center gap-1 text-xs font-medium uppercase tracking-[0.14em]">
          <span className="opacity-75">{t("single.per_administration")}</span>
          <Hint topic="single_dose" className="text-primary-foreground/80 print:hidden" />
        </div>
        <div data-testid="rounded" className="mt-1 font-mono text-5xl font-medium tracking-tight sm:text-6xl">
          <Q q={result.rounded} />
        </div>
        <div className="mt-2 text-sm opacity-75">
          {t("result.for")} <Q q={result.daily_dose} /> · <Q q={result.weight_kg} />
        </div>
        <div data-testid="doses-per-day" className="text-sm opacity-75">
          {t("single.doses_per_day", { count: String(result.doses_per_day) })}
        </div>
      </div>
      <div className="flex flex-col gap-1 px-6 py-5 sm:px-8">
        <p data-testid="draw" className="text-lg">
          {drawLine(result, t, locale)}
        </p>
        <p data-testid="exact" className="text-sm text-muted-foreground">
          {exactLine(result, t, locale)}
        </p>
      </div>
    </Card>
  );
}

/** Folded details: the version trace, calculation path and notes (V2-08). */
function Details({ result }: { result: SingleDoseOk }) {
  const { t } = useTranslation();
  const locale = useLocale();
  return (
    <DetailsFold>
      <p className="text-sm">
        {t("prepare.trace", { name: titleText(result.version.title, result.version.protocol_name, t, locale), number: String(result.trace.version_number) })}
      </p>
      <Facts rows={result.version.notes.map((n, i) => [i === 0 ? t("notes") : "", n] as [string, string])} />
      <div data-testid="path" className="flex flex-col gap-2 print:hidden">
        <div className="text-sm font-medium">{t("result.path_title")}</div>
        <CalculationPath derivation={result.exact} />
      </div>
      <Findings findings={result.findings} only={["info"]} />
      <p className="text-sm text-muted-foreground">{t("prepare.not_checked")}</p>
      <p className="text-xs text-muted-foreground">{t("result.disclaimer")}</p>
    </DetailsFold>
  );
}

/** The essentials as plain text for the cross-check; current result only. */
async function copyResult(r: DrawableResult, t: T, locale: Locale) {
  const q = (value: Quantity | null) => formatQuantity(value, locale);
  const lines = [
    `${t("prepare.trace", { name: titleText(r.version.title, r.version.protocol_name, t, locale), number: String(r.trace.version_number) })}${r.version.fictitious ? ` (${t("fictitious")})` : ""}`,
    `${t("single.daily_dose")}: ${q(r.daily_dose)}${r.daily_dose_entered.unit !== r.daily_dose.unit ? ` (${q(r.daily_dose_entered)})` : ""} · ${t("weight")}: ${q(r.weight_kg)}`,
    `${t("single.per_administration")}: ${q(r.rounded)}`,
    t("single.doses_per_day", { count: String(r.doses_per_day) }),
    drawLine(r, t, locale),
    exactLine(r, t, locale),
    ...r.findings.filter((f) => f.severity !== "info").map((f) => `! ${findingText(f, t, locale, "single")}`),
    t("prepare.not_checked"),
    t("result.disclaimer"),
  ];
  try {
    await navigator.clipboard.writeText(lines.join("\n"));
    toast.success(t("result.copied"));
  } catch {
    toast.error(t("result.copy_failed"));
  }
}
