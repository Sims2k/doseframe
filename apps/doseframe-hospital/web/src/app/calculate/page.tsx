"use client";

import { CopyIcon, PrinterIcon, RotateCcwIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { ErrorAlert } from "@/components/error-alert";
import { BlockedCard, FlowHeader, FlowSummary, type Patient, PatientStep, ProtocolStep } from "@/components/flows/steps";
import { prescriptionFor, useStepFlow } from "@/components/flows/use-step-flow";
import { Hint } from "@/components/hint";
import { useCase, useLocale } from "@/components/providers";
import { Percent, Q, QuantityField } from "@/components/quantity";
import {
  CalculationPath,
  DetailsFold,
  Facts,
  findingText,
  Findings,
  PreparationFacts,
  PreparationSteps,
  preparationFactLines,
  preparationLines,
  UnavailablePanel,
  usualRangeText,
} from "@/components/results";
import { SingleDosePanel } from "@/components/single-dose-panel";
import { PrintSyringeLabel } from "@/components/syringe-label";
import { useEscapeBack } from "@/components/stepper";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { UnitSelect } from "@/components/unit-select";
import type { CalculationOk, CalculationResponse, Match, Quantity } from "@/lib/api";
import { titleText } from "@/lib/protocol-title";
import { formatDecimal, formatQuantity, type Locale } from "@/lib/numbers";
import { useLiveResult } from "@/lib/use-live-result";

type CalculationBody = {
  version_id: string;
  weight: Quantity;
  dose: Quantity;
  stock_label: string | null;
  setting: Quantity | null;
};

/** How long "Neue Zubereitung" stays after weight, dose or stock solution changed. */
const NEW_PREPARATION_MS = 3000;

/**
 * Prepare a new perfusor: patient, protocol, then one live panel. Finished steps shrink to one
 * line with a way back. The confirmed protocol is kept in the in-memory case (P-01).
 */
export default function CalculatePage() {
  const { t } = useTranslation();
  const { route, setRoute, setCalculation } = useCase();
  const flow = useStepFlow<null>();
  const { step, patient, match, prescription, setPrescription, setDraftWeight } = flow;
  const [doseCleared, setDoseCleared] = useState(false);
  const initialDose = match ? prescriptionFor(prescription, match) : null;
  const updateDose = (dose: Quantity | null) => {
    if (match) setPrescription(dose ? { workflow: match.workflow, dose } : null);
    setDoseCleared(false);
  };
  const steps = [t("flow.patient"), t("flow.protocol"), t("flow.prepare")];
  const { restart: restartFlow, back: backFlow } = flow;
  const restart = useCallback(() => {
    setCalculation(null);
    setRoute(null);
    setDoseCleared(false);
    restartFlow();
  }, [setRoute, setCalculation, restartFlow]);
  const back = useCallback(() => {
    if (step === 2) {
      setRoute(null);
      setCalculation(null);
    }
    setDoseCleared(false);
    backFlow();
  }, [step, setRoute, setCalculation, backFlow]);
  useEscapeBack(step > 0 ? back : null);

  return (
    <div key={flow.round} className="flex flex-col gap-6">
      <FlowHeader steps={steps} step={step} heading={
          step === 2 && route?.workflow === "single_dose" ? t("calculate.heading_single_dose") : t(`calculate.heading_${step}`)
        } />

      {patient && step === 1 && <FlowSummary patient={patient} match={null} onChange={restart} />}

      {step === 0 && (
        <PatientStep
          initial={flow.lastPatient}
          onNext={(medication, weight) => flow.setPatient({ medication, weight })}
        />
      )}
      {step === 1 && patient && (
        <ProtocolStep medication={patient.medication} weight={patient.weight} onConfirm={(next) => {
          if (prescription && !prescriptionFor(prescription, next)) {
            setPrescription(null);
            setDoseCleared(true);
          }
          flow.setMatch(next);
        }} />
      )}
      {step === 2 && (
        <div className="-mt-2 print:hidden">
          <Button type="button" variant="link" className="h-auto p-0" onClick={back}>
            {t("flow.other_protocol")}
          </Button>
        </div>
      )}
      {step === 2 && doseCleared && <p role="status" className="text-sm text-muted-foreground">{t("flow.dose_cleared")}</p>}
      {step === 2 && patient && match && route?.workflow === "infusion" && (
        <PreparePanel key={match.version.version_id} patient={patient} match={match} onNew={restart} initialDose={initialDose} onDose={updateDose} onWeight={setDraftWeight} />
      )}
      {step === 2 && patient && match && route?.workflow === "single_dose" && (
        <SingleDosePanel key={match.version.version_id} patient={patient} match={match} onNew={restart} initialDose={initialDose} onDose={updateDose} onWeight={setDraftWeight} />
      )}
    </div>
  );
}

/**
 * Weight, dose and stock solution define the syringe; a change means a new preparation. The pump
 * setting is only a what-if and keeps the prescribed dose (V2-04). Every number comes from the
 * reply that belongs to the inputs on screen now; an earlier reply is shown only while the new
 * one is calculated, muted and never printed or copied (V2-20).
 */
function PreparePanel({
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
  const router = useRouter();
  const { setCalculation } = useCase();
  const stockId = useId();
  const version = match.version;
  const stocks = version.stock_solutions;
  const weightUnits = { default: match.units.weight[0] ?? "kg", usual: match.units.weight.slice(1), more: [] };

  const [weight, setWeight] = useState<string | null>(patient.weight.value);
  const [weightUnit, setWeightUnit] = useState(patient.weight.unit);
  const [dose, setDose] = useState<string | null>(initialDose?.value ?? null);
  const [doseUnit, setDoseUnit] = useState(initialDose?.unit ?? match.units.dose.default);
  const [stock, setStock] = useState(stocks[0]?.label ?? "");
  const [setting, setSetting] = useState<string | null>(null);
  const [settingInvalid, setSettingInvalid] = useState(false);
  const [settingInput, setSettingInput] = useState({ revision: 0, initial: "", fromStep: false });
  const [view, setView] = useState<string | null>(null);
  const [fresh, setFresh] = useState(0);

  const body: CalculationBody | null =
    weight && dose && !settingInvalid
      ? {
          version_id: version.version_id,
          weight: { value: weight, unit: weightUnit },
          dose: { value: dose, unit: doseUnit },
          stock_label: stock || null,
          setting: setting ? { value: setting, unit: "ml/h" } : null,
        }
      : null;
  const live = useLiveResult<CalculationBody, CalculationResponse>("/calculations", body);
  const inputKey = JSON.stringify(body);
  useEffect(() => {
    setCalculation(null);
  }, [inputKey, setCalculation]);
  const ok = live.current?.status === "ok" ? live.current : null;
  const previous = live.pending && live.previous?.status === "ok" ? live.previous : null;

  // "Neue Zubereitung" after a change to what defines the syringe, while a result is on screen.
  const preparationChanged = () => {
    if (ok || fresh) setFresh((n) => n + 1);
    if (settingInput.fromStep) {
      setSetting(null);
      setSettingInput((current) => ({ revision: current.revision + 1, initial: "", fromStep: false }));
    }
  };
  useEffect(() => {
    if (!fresh) return;
    const timer = setTimeout(() => setFresh(0), NEW_PREPARATION_MS);
    return () => clearTimeout(timer);
  }, [fresh]);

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
            setWeightUnit(unit);
            onWeight(weight ? { value: weight, unit } : null);
            preparationChanged();
          }}
          conversion={ok?.weight_kg ?? null}
          initial={formatDecimal(patient.weight.value, locale, 34)}
          onValue={(value) => {
            setWeight(value);
            onWeight(value ? { value, unit: weightUnit } : null);
            preparationChanged();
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
                setStock(event.target.value);
                preparationChanged();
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
            label={t("prepare.dose")}
            name="dose"
            size="lg"
            autoFocus
            help="dose_unit"
            initial={initialDose ? formatDecimal(initialDose.value, locale, 34) : ""}
            unit={doseUnit}
            units={match.units.dose}
            onUnit={(unit) => {
              setDoseUnit(unit);
              onDose(dose ? { value: dose, unit } : null);
              preparationChanged();
            }}
            conversion={ok?.dose ?? null}
            hintHelp="usual_range"
            hint={ok?.usual_range ? t("prepare.usual", { range: usualRangeText(ok.usual_range, locale) }) : undefined}
            onValue={(value) => {
              setDose(value);
              onDose(value ? { value, unit: doseUnit } : null);
              preparationChanged();
            }}
          />
        </div>
        <div className="flex flex-col gap-3 sm:col-span-2">
          <QuantityField
            key={settingInput.revision}
            initial={settingInput.initial}
            label={t("prepare.setting")}
            name="setting"
            unit="ml/h"
            help="setting"
            hint={t("prepare.setting_hint")}
            onValue={(value) => {
              setSetting(value);
              if (settingInput.fromStep) setSettingInput((current) => ({ ...current, fromStep: false }));
            }}
            onInvalid={setSettingInvalid}
          />
          {ok && (ok.setting_steps?.length ?? 0) > 0 && (
            <section className="flex flex-col gap-2 print:hidden">
              <h2 className="text-sm font-semibold">{t("prepare.setting_steps")}</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                {ok.setting_steps.map((step) => (
                  <div key={step.setting.value} className="flex flex-col gap-2">
                    <Button
                      variant="outline"
                      className="h-auto flex-wrap whitespace-normal py-3"
                      aria-pressed={setting === step.setting.value}
                      disabled={step.findings.some((finding) => finding.severity === "block")}
                      onClick={() => {
                        setSetting(step.setting.value);
                        setSettingInvalid(false);
                        setSettingInput((current) => ({
                          revision: current.revision + 1,
                          initial: formatDecimal(step.setting.value, locale, 34),
                          fromStep: true,
                        }));
                      }}
                    >
                      <Q q={step.setting} digits={12} />
                      <span aria-hidden>·</span>
                      <Q q={step.delivered_dose} digits={6} />
                      <Percent value={step.deviation_pct} />
                    </Button>
                    <Findings
                      findings={step.findings.filter((finding) => !ok.findings.some(
                        (shown) => shown.code === finding.code && shown.message === finding.message,
                      ))}
                      only={["block", "warn"]}
                    />
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      </div>

      <div className="flex flex-col gap-4" aria-live="polite">
        {ok ? (
          <div data-current="true" className="flex flex-col gap-4">
            <MainAnswers result={ok} fresh={fresh > 0} />
            <UsualLine result={ok} />
            <Findings findings={ok.findings} only={["block", "warn"]} />
            {ok.setting && ok.dose_at_setting && <DoseAtSetting result={ok} view={view} onView={setView} />}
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
            <MainAnswers result={previous} />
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
        <Button
          variant="outline"
          size="lg"
          disabled={!ok}
          onClick={() => {
            if (!ok) return;
            setCalculation(ok);
            router.push("/cross-check");
          }}
        >
          {t("prepare.cross_check")}
        </Button>
        <div className="flex gap-1 sm:ml-auto">
          <Button variant="ghost" size="lg" disabled={!ok} onClick={() => ok && copyResult(ok, t, locale)}>
            <CopyIcon />
            {t("result.copy")}
          </Button>
          <PrintSyringeLabel data={ok ? {
            kind: "infusion",
            drugAmount: ok.preparation?.drug_amount ?? null,
            finalVolume: ok.preparation?.final_volume ?? null,
            drug: ok.version.medication_name,
            protocol: titleText(ok.version.title, ok.version.protocol_name, t, locale),
            concentration: ok.preparation?.final_concentration ?? ok.concentration?.value ?? null,
            diluent: ok.preparation?.steps.find((step) => step.kind === "fill_up")?.substance ?? null,
            calculated: ok.exact_rate.value,
            setting: ok.setting,
          } : null} />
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

/** The two main answers: the rate to set and how to prepare the syringe. */
function MainAnswers({ result, fresh }: { result: CalculationOk; fresh?: boolean }) {
  const { t } = useTranslation();
  const preparation = result.preparation;
  return (
    <Card className="gap-0 overflow-hidden py-0">
      <div className="bg-primary px-6 py-6 text-primary-foreground sm:px-8">
        <div className="flex items-center gap-1 text-xs font-medium uppercase tracking-[0.14em]">
          <span className="opacity-75">{t("result.pump")}</span>
          <Hint
            topic="pump_rate"
            className="text-primary-foreground/70 hover:bg-primary-foreground/15 hover:text-primary-foreground print:hidden"
          />
        </div>
        <div data-testid="rate" className="mt-1 font-mono text-5xl font-medium tracking-tight sm:text-6xl">
          <Q q={result.exact_rate.value} digits={6} />
        </div>
        <div className="mt-2 text-sm opacity-75">
          {t("result.for")} <Q q={result.dose} /> · <Q q={result.weight_kg} />
        </div>
      </div>
      {result.suggested_setting && (
        <div className="flex flex-col gap-3 border-b px-6 py-5 sm:px-8">
          <div className="text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">
            {t("result.suggested")}
          </div>
          <dl className="grid gap-4 sm:grid-cols-3">
            <Figure label={t("result.setting")}>
              <Q q={result.suggested_setting} />
            </Figure>
            <Figure label={t("result.dose_at_setting")}>
              <Q q={result.suggested_dose} />
            </Figure>
            <Figure label={t("result.deviation")}>
              <Percent value={result.suggested_deviation_pct} />
            </Figure>
          </dl>
        </div>
      )}
      {preparation && (
        <div className="flex flex-col gap-4 px-6 py-6 sm:px-8">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">
              {t("result.syringe")}
            </span>
            {fresh && <Badge variant="warning">{t("prepare.new_preparation")}</Badge>}
          </div>
          <div data-testid="preparation">
            <PreparationFacts preparation={preparation} />
          </div>
          {preparation.steps.some((s) => s.kind === "dilute") && <PreparationSteps preparation={preparation} />}
        </div>
      )}
    </Card>
  );
}

function Figure({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-xl">{children}</dd>
    </div>
  );
}

/** Within the usual range, or nothing: a dose limit warning shows as an amber finding instead. */
function UsualLine({ result }: { result: CalculationOk }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const outside = result.findings.some((f) => f.severity === "warn" && /^dose_.*_limit$/.test(f.code));
  if (outside || !result.usual_range) return null;
  return (
    <p className="text-sm text-muted-foreground">
      {t("prepare.in_usual_range", { weight: formatQuantity(result.weight_kg, locale) })}
    </p>
  );
}

/**
 * What the entered pump setting delivers. The unit switch only chooses which of the returned
 * views is shown; it converts nothing and leaves the prescription alone (V2-19).
 */
function DoseAtSetting({
  result,
  view,
  onView,
}: {
  result: CalculationOk;
  view: string | null;
  onView: (unit: string) => void;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const views = result.dose_views;
  const shown = views.find((v) => v.unit === view) ?? views[0] ?? result.dose_at_setting?.value ?? null;
  return (
    <div className="rounded-lg bg-muted p-4">
      <dl className="grid gap-4 sm:grid-cols-3">
        <Figure label={t("result.setting")}>
          <Q q={result.setting} />
        </Figure>
        <div>
          <dt className="text-xs text-muted-foreground">{t("prepare.dose_at_setting")}</dt>
          <dd data-testid="dose-at-setting" className="flex items-baseline gap-1 text-xl">
            {shown && (
              <>
                <span className="font-mono tabular-nums">{formatDecimal(shown.value, locale)}</span>{" "}
                {views.length > 1 ? (
                  <UnitSelect
                    unit={shown.unit}
                    units={{ default: views[0].unit, usual: views.slice(1).map((v) => v.unit), more: [] }}
                    onUnit={onView}
                  />
                ) : (
                  <span className="font-mono opacity-70">{shown.unit}</span>
                )}
              </>
            )}
          </dd>
        </div>
        <div>
          <dt className="flex items-center gap-0.5 text-xs text-muted-foreground">
            {t("result.deviation")}
            <Hint topic="deviation" className="-my-1" />
          </dt>
          <dd className="text-xl">
            <Percent value={result.deviation_pct} />
          </dd>
        </div>
      </dl>
    </div>
  );
}

/** Folded details: the version trace, calculation path and notes (V2-08). */
function Details({ result }: { result: CalculationOk }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const preparation = result.preparation;
  return (
    <DetailsFold>
      <p className="text-sm">
        {t("prepare.trace", { name: titleText(result.version.title, result.version.protocol_name, t, locale), number: String(result.trace.version_number) })}
      </p>
      <Facts
        rows={[
          ...(result.version.device_name ? [[t("prepare.device"), result.version.device_name] as [string, string]] : []),
          ...(preparation?.shelf_life_note
            ? [[t("preparation.shelf_life"), preparation.shelf_life_note] as [string, string]]
            : []),
          ...result.version.notes.map((n, i) => [i === 0 ? t("notes") : "", n] as [string, string]),
        ]}
      />
      <div className="flex flex-col gap-2 print:hidden">
        <div className="text-sm font-medium">{t("result.path_title")}</div>
        <CalculationPath derivation={result.exact_rate} />
      </div>
      <Findings findings={result.findings} only={["info"]} />
      <p className="text-sm text-muted-foreground">{t("prepare.not_checked")}</p>
      <p className="text-xs text-muted-foreground">{t("result.disclaimer")}</p>
    </DetailsFold>
  );
}

/** The essentials as plain text, in the order the second person checks them; current result only. */
async function copyResult(r: CalculationOk, t: (key: string, options?: Record<string, string>) => string, locale: Locale) {
  const q = (value: Quantity | null, digits = 4) => formatQuantity(value, locale, digits);
  const p = r.preparation;
  const lines = [
    `${t("prepare.trace", { name: titleText(r.version.title, r.version.protocol_name, t, locale), number: String(r.trace.version_number) })}${r.version.fictitious ? ` (${t("fictitious")})` : ""}`,
    `${t("prepare.dose")}: ${q(r.dose)}${r.dose_entered.unit !== r.dose.unit ? ` (${q(r.dose_entered)})` : ""} · ${t("weight")}: ${q(r.weight_kg)}`,
    `${t("result.pump")}: ${q(r.exact_rate.value, 6)}`,
    ...(r.suggested_setting ? [`${t("result.suggested")}: ${q(r.suggested_setting)}`] : []),
    ...(r.setting && r.dose_at_setting
      ? [`${t("result.setting")}: ${q(r.setting)} → ${q(r.dose_at_setting.value)}`]
      : []),
    ...(p
      ? [
          `${t("result.syringe")}:`,
          ...preparationFactLines(p, t, locale),
          ...(p.steps.some((s) => s.kind === "dilute") ? preparationLines(p, t, locale) : []),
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
