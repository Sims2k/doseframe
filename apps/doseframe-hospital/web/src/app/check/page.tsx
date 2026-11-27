"use client";

import { CopyIcon, PrinterIcon, RotateCcwIcon } from "lucide-react";
import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { ErrorAlert } from "@/components/error-alert";
import { BlockedCard, FlowHeader, FlowSummary, type Patient, PatientStep, ProtocolStep } from "@/components/flows/steps";
import { useStepFlow } from "@/components/flows/use-step-flow";
import { Hint } from "@/components/hint";
import { useCase, useLocale } from "@/components/providers";
import { Percent, Q, QuantityField } from "@/components/quantity";
import {
  CalculationPath,
  DetailsFold,
  Facts,
  findingText,
  Findings,
  UnavailablePanel,
  usualRangeText,
} from "@/components/results";
import { useEscapeBack } from "@/components/stepper";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { UnitSelect } from "@/components/unit-select";
import type { Match, Quantity, ReverseCheckOk, ReverseCheckResponse } from "@/lib/api";
import { titleText } from "@/lib/protocol-title";
import { formatDecimal, formatPercent, formatQuantity, type Locale } from "@/lib/numbers";
import { useLiveResult } from "@/lib/use-live-result";

/** What the syringe label says; both are empty when the syringe was prepared as the protocol says. */
type Label = { amount: Quantity | null; volume: string | null };

type CheckBody = {
  version_id: string;
  weight: Quantity;
  rate: Quantity;
  label_drug_amount: Quantity | null;
  label_final_volume: Quantity | null;
  prescribed_dose: Quantity | null;
  running_for: Quantity | null;
};

/**
 * Check a running perfusor: patient, protocol, the syringe label, then one live panel. The label
 * is fixed once entered; the in-memory route (P-01) is the single source of the confirmed version.
 */
export default function CheckPage() {
  const { t } = useTranslation();
  const { route, setRoute } = useCase();
  const flow = useStepFlow<Label>();
  // Kept so that "ändern" shows the label values again; a new case forgets them.
  const [lastLabel, setLastLabel] = useState<Label | null>(null);
  const { step, patient, match, result: label } = flow;
  const steps = [t("flow.patient"), t("flow.protocol"), t("flow.label"), t("flow.pump")];
  const { restart: restartFlow, back: backFlow } = flow;
  const restart = useCallback(() => {
    setRoute(null);
    setLastLabel(null);
    restartFlow();
  }, [setRoute, restartFlow]);
  const back = useCallback(() => {
    if (step === 2) {
      setRoute(null);
      setLastLabel(null);
    }
    backFlow();
  }, [step, setRoute, backFlow]);
  useEscapeBack(step > 0 ? back : null);

  return (
    <div key={flow.round} className="flex flex-col gap-6">
      <FlowHeader steps={steps} step={step} heading={t(`check.heading_${step}`)} />

      {patient && step === 1 && <FlowSummary patient={patient} match={null} onChange={restart} />}

      {step === 0 && (
        <PatientStep
          initial={flow.lastPatient}
          onNext={(medication, weight) => flow.setPatient({ medication, weight })}
        />
      )}
      {step === 1 && patient && (
        <ProtocolStep medication={patient.medication} weight={patient.weight} onConfirm={flow.setMatch} />
      )}
      {step >= 2 && patient && match && route?.workflow === "single_dose" && (
        <>
          <FlowSummary patient={patient} match={match} onChange={restart} />
          <Alert variant="warning">
            <AlertDescription>{t("prepare.single_dose_pending")}</AlertDescription>
          </Alert>
        </>
      )}
      {step === 2 && patient && match && route?.workflow === "infusion" && (
        <>
          <FlowSummary patient={patient} match={match} onChange={restart} />
          <LabelStep
            match={match}
            initial={lastLabel}
            onNext={(next) => {
              setLastLabel(next);
              flow.setResult(next);
            }}
          />
        </>
      )}
      {step === 3 && patient && match && label && route?.workflow === "infusion" && (
        <CheckPanel
          key={match.version.version_id}
          patient={patient}
          match={match}
          versionId={route.versionId}
          label={label}
          onChangeLabel={back}
          onNew={restart}
        />
      )}
    </div>
  );
}

/** The drug amount of the label has the unit of the stock solution's strength, e.g. "mg". */
function amountUnitOf(match: Match): string {
  return match.version.stock_solutions[0]?.strength.unit.split("/")[0] ?? "mg";
}

/** The label values; both or none (without them the protocol concentration applies). */
function LabelStep({ match, initial, onNext }: { match: Match; initial: Label | null; onNext: (label: Label) => void }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const stockUnit = amountUnitOf(match);
  const units = stockUnit === "IU" ? undefined : { default: stockUnit, usual: ["mg", "µg", "g"], more: [] };
  const [amount, setAmount] = useState<string | null>(initial?.amount?.value ?? null);
  const [amountUnit, setAmountUnit] = useState(initial?.amount?.unit ?? stockUnit);
  const [volume, setVolume] = useState<string | null>(initial?.volume ?? null);
  const [amountInvalid, setAmountInvalid] = useState(false);
  const [volumeInvalid, setVolumeInvalid] = useState(false);
  const enteredAmount = amount === null ? null : { value: amount, unit: amountUnit };
  const conversion = useLiveResult<{ amount: Quantity; target_unit: string }, { amount: Quantity }>(
    "/label-amount-conversions",
    enteredAmount && amountUnit !== stockUnit ? { amount: enteredAmount, target_unit: stockUnit } : null,
  );
  const needsLabel = match.requires_label_concentration === true;
  const complete = !amountInvalid && !volumeInvalid
    && (needsLabel ? amount !== null && volume !== null : (amount === null) === (volume === null));
  const text = (value: string | null | undefined) => (value ? formatDecimal(value, locale, 34) : "");
  return (
    <form
      className="flex flex-col gap-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (complete) onNext({ amount: enteredAmount, volume });
      }}
    >
      <div>
        <h2 className="text-lg font-medium">{t("check.label_title")}</h2>
        <p className="text-sm text-muted-foreground">{t(needsLabel ? "check.label_required" : "check.label_hint")}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <QuantityField
          label={t("check.label_amount")}
          unit={amountUnit}
          units={units}
          onUnit={setAmountUnit}
          conversion={conversion.current?.amount}
          name="label_amount"
          initial={text(initial?.amount?.value)}
          onValue={setAmount}
          onInvalid={setAmountInvalid}
        />
        <QuantityField
          label={t("check.label_volume")}
          unit="ml"
          name="label_volume"
          initial={text(initial?.volume)}
          onValue={setVolume}
          onInvalid={setVolumeInvalid}
        />
      </div>
      <div>
        <Button type="submit" size="xl" disabled={!complete}>
          {t("check.label_next")}
        </Button>
      </div>
    </form>
  );
}

/**
 * Weight, rate on the pump and running time give the delivered dose for the fixed label. Every
 * number comes from the reply that belongs to the inputs on screen now; an earlier reply is shown
 * only while the new one is calculated, muted and never printed or copied (V2-20).
 */
function CheckPanel({
  patient,
  match,
  versionId,
  label,
  onChangeLabel,
  onNew,
}: {
  patient: Patient;
  match: Match;
  versionId: string;
  label: Label;
  onChangeLabel: () => void;
  onNew: () => void;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const weightUnits = { default: match.units.weight[0] ?? "kg", usual: match.units.weight.slice(1), more: [] };
  const runningUnits = { default: "h", usual: ["min"], more: [] };

  const [weight, setWeight] = useState<string | null>(patient.weight.value);
  const [weightUnit, setWeightUnit] = useState(patient.weight.unit);
  const [rate, setRate] = useState<string | null>(null);
  const [runningFor, setRunningFor] = useState<string | null>(null);
  const [runningUnit, setRunningUnit] = useState(runningUnits.default);
  const [prescribed, setPrescribed] = useState<string | null>(null);
  // An optional field with unreadable text must not be dropped from the request: no request, no current result.
  const [runningInvalid, setRunningInvalid] = useState(false);
  const [prescribedInvalid, setPrescribedInvalid] = useState(false);
  const [doseUnit, setDoseUnit] = useState(match.units.dose.default);
  const [view, setView] = useState<string | null>(null);

  const body: CheckBody | null =
    weight && rate && !runningInvalid && !prescribedInvalid
      ? {
          version_id: versionId,
          weight: { value: weight, unit: weightUnit },
          rate: { value: rate, unit: "ml/h" },
          label_drug_amount: label.amount,
          label_final_volume: label.volume ? { value: label.volume, unit: "ml" } : null,
          prescribed_dose: prescribed ? { value: prescribed, unit: doseUnit } : null,
          running_for: runningFor ? { value: runningFor, unit: runningUnit } : null,
        }
      : null;
  const live = useLiveResult<CheckBody, ReverseCheckResponse>("/reverse-checks", body);
  const ok = live.current?.status === "ok" ? live.current : null;
  const previous = live.pending && live.previous?.status === "ok" ? live.previous : null;
  const labelText =
    label.amount && label.volume
      ? `${formatQuantity(label.amount, locale, 34)} / ${formatQuantity({ value: label.volume, unit: "ml" }, locale)}`
      : t("check.label_protocol");

  return (
    <div className="flex flex-col gap-6">
      <FlowSummary
        patient={patient}
        match={match}
        weight={weight ? { value: weight, unit: weightUnit } : null}
        onChange={onNew}
      />

      <div
        data-testid="label-locked"
        className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-lg bg-muted px-4 py-3 text-sm"
      >
        <span className="text-muted-foreground">{t("check.label_locked")}</span>
        <span className="font-mono tabular-nums">{labelText}</span>
        <Button variant="link" size="sm" className="print:hidden" onClick={onChangeLabel}>
          {t("flow.change")}
        </Button>
      </div>

      <div className="grid gap-6 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <QuantityField
            label={t("check.rate")}
            name="rate"
            size="lg"
            autoFocus
            help="running_rate"
            unit="ml/h"
            onValue={setRate}
          />
        </div>
        <QuantityField
          label={t("prepare.weight")}
          name="weight"
          unit={weightUnit}
          units={weightUnits}
          onUnit={setWeightUnit}
          conversion={ok?.weight_kg ?? null}
          initial={formatDecimal(patient.weight.value, locale, 34)}
          onValue={setWeight}
        />
        <QuantityField
          label={t("check.running_for")}
          name="running_for"
          unit={runningUnit}
          units={runningUnits}
          onUnit={setRunningUnit}
          onValue={setRunningFor}
          onInvalid={setRunningInvalid}
        />
        <QuantityField
          label={`${t("check.prescribed")} (${t("optional")})`}
          name="prescribed"
          unit={doseUnit}
          units={match.units.dose}
          onUnit={setDoseUnit}
          conversion={ok?.prescribed_dose ?? null}
          onValue={setPrescribed}
          onInvalid={setPrescribedInvalid}
        />
      </div>

      <div className="flex flex-col gap-4" aria-live="polite">
        {ok ? (
          <div data-current="true" className="flex flex-col gap-4">
            <Delivered result={ok} view={view} onView={setView} />
            <Findings findings={ok.findings} only={["block", "warn"]} />
            <Details result={ok} />
          </div>
        ) : live.current?.status === "blocked" ? (
          <BlockedCard findings={live.current.findings} />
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
            <Delivered result={previous} view={null} />
          </div>
        ) : live.pending ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Spinner aria-hidden />
            {t("prepare.calculating")}
          </p>
        ) : null}
        {!ok && <p className="print-only text-lg font-medium">{t("prepare.no_current")}</p>}
      </div>

      <div className="flex flex-wrap items-center gap-2 print:hidden">
        <div className="flex gap-1 sm:ml-auto">
          <Button variant="ghost" size="lg" disabled={!ok} onClick={() => ok && copyResult(ok, labelText, t, locale)}>
            <CopyIcon />
            {t("result.copy")}
          </Button>
          <Button variant="ghost" size="lg" disabled={!ok} onClick={() => window.print()}>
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

/**
 * The delivered dose, the estimate of the infused volume and the comparison with the prescription.
 * The unit switch only chooses one of the returned views; it converts nothing (V2-19). Without
 * `onView` the unit is plain text. Never a preparation (V2-04).
 */
function Delivered({
  result,
  view,
  onView,
}: {
  result: ReverseCheckOk;
  view: string | null;
  onView?: (unit: string) => void;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const views = result.dose_views;
  const shown = views.find((v) => v.unit === view) ?? views[0] ?? result.delivered_dose.value;
  return (
    <Card className="border-primary bg-primary text-primary-foreground">
      <CardContent className="flex flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="font-sans text-xs font-medium uppercase tracking-[0.14em] opacity-75">
              {t("check.delivered")}
            </h2>
            <div data-testid="delivered" className="mt-1 flex items-baseline gap-2 font-mono text-5xl font-medium tracking-tight">
              <span className="tabular-nums">{formatDecimal(shown.value, locale, 6)}</span>
              {onView && views.length > 1 ? (
                <UnitSelect
                  unit={shown.unit}
                  units={{ default: views[0].unit, usual: views.slice(1).map((v) => v.unit), more: [] }}
                  onUnit={onView}
                  className="text-lg text-primary-foreground/80 hover:text-accent-foreground"
                />
              ) : (
                <span className="text-lg opacity-75">{shown.unit}</span>
              )}
            </div>
            {result.usual_range && (
              <div className="mt-1 flex items-center gap-1 text-sm opacity-80">
                {t("prepare.usual", { range: usualRangeText(result.usual_range, locale) })}
                <Hint topic="usual_range" className="-my-1 text-primary-foreground/80 print:hidden" />
              </div>
            )}
          </div>
          {result.prescribed_dose && (
            <div className="text-right">
              <div className="text-sm opacity-80">
                {t("check.compared")} <Q q={result.prescribed_dose} />
              </div>
              <div data-testid="deviation" className="text-2xl font-semibold">
                <Percent value={result.deviation_pct} />
              </div>
            </div>
          )}
        </div>
        {result.infused && (
          <div className="border-t border-primary-foreground/20 pt-3">
            <p data-testid="infused" className="flex items-center gap-1 text-lg">
              {t("check.infused", { volume: formatQuantity(result.infused.volume, locale) })}
              <Hint topic="infused_estimate" className="text-primary-foreground/80 print:hidden" />
            </p>
            <p className="text-sm opacity-80">
              {t("check.infused_drug", { amount: formatQuantity(result.infused.drug_amount, locale) })}
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

/** Folded details: the version trace, concentration used and calculation path (V2-08). */
function Details({ result }: { result: ReverseCheckOk }) {
  const { t } = useTranslation();
  const locale = useLocale();
  return (
    <DetailsFold>
      <p className="text-sm">
        {t("prepare.trace", { name: titleText(result.version.title, result.version.protocol_name, t, locale), number: String(result.trace.version_number) })}
      </p>
      <Facts
        rows={[
          ...(result.version.device_name ? [[t("prepare.device"), result.version.device_name] as [string, React.ReactNode]] : []),
          [
            t("check.concentration_used"),
            <span key="c">
              <Q q={result.concentration} /> ({t(`check.source_${result.concentration_source}`)})
            </span>,
          ],
          [t("check.protocol_concentration"), <Q key="p" q={result.protocol_concentration} />],
          ...(result.implied_preparation_weight
            ? [[t("check.prepared_for"), <Q key="w" q={result.implied_preparation_weight} />] as [string, React.ReactNode]]
            : []),
        ]}
      />
      <div className="flex flex-col gap-2 print:hidden">
        <div className="text-sm font-medium">{t("result.path_title")}</div>
        <CalculationPath derivation={result.delivered_dose} />
      </div>
      <Findings findings={result.findings} only={["info"]} />
      <p className="text-sm text-muted-foreground">{t("prepare.not_checked")}</p>
      <p className="text-xs text-muted-foreground">{t("result.disclaimer")}</p>
    </DetailsFold>
  );
}

/** The essentials as plain text; current result only. */
async function copyResult(
  r: ReverseCheckOk,
  labelText: string,
  t: (key: string, options?: Record<string, string>) => string,
  locale: Locale,
) {
  const q = (value: Quantity | null, digits = 4) => formatQuantity(value, locale, digits);
  const lines = [
    `${t("prepare.trace", { name: titleText(r.version.title, r.version.protocol_name, t, locale), number: String(r.trace.version_number) })}${r.version.fictitious ? ` (${t("fictitious")})` : ""}`,
    `${t("check.label_locked")}: ${labelText}`,
    `${t("weight")}: ${q(r.weight_kg)} · ${t("check.rate")}: ${q(r.rate)}`,
    // The copy uses the canonical first view (protocol unit), not the view switched on screen.
    `${t("check.delivered")}: ${q(r.dose_views[0] ?? r.delivered_dose.value, 6)}`,
    ...(r.prescribed_dose && r.deviation_pct !== null
      ? [`${t("check.compared")} ${q(r.prescribed_dose)}: ${formatPercent(r.deviation_pct, locale)}`]
      : []),
    ...(r.infused
      ? [
          t("check.infused", { volume: q(r.infused.volume) }),
          t("check.infused_drug", { amount: q(r.infused.drug_amount) }),
        ]
      : []),
    ...r.findings.filter((f) => f.severity !== "info").map((f) => `! ${findingText(f, t, locale)}`),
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
