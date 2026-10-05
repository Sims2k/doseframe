"use client";

import { CopyIcon, PrinterIcon, RotateCcwIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { type Medication, PatientStep, ProtocolStep } from "@/components/flows/steps";
import { Hint } from "@/components/hint";
import { useCase, useLocale } from "@/components/providers";
import { Percent, Q, QuantityField } from "@/components/quantity";
import {
  CalculationPath,
  Facts,
  Findings,
  PreparationSteps,
  preparationLines,
  UnavailablePanel,
} from "@/components/results";
import { KeyHints, StepSummary, Stepper, useEscapeBack } from "@/components/stepper";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ApiError, type CalculationOk, type CalculationResponse, type Match, post } from "@/lib/api";
import { toast } from "sonner";
import { formatDecimal, type Locale, localizeNumbers, sameDecimal } from "@/lib/numbers";

type Patient = { medication: Medication; weight: string };

/**
 * Prepare a new perfusor, one step at a time: patient, protocol, dose, result. Only the current
 * step is on the page; finished steps shrink to one line with a way back.
 */
export default function CalculatePage() {
  const { t } = useTranslation();
  const { setCalculation } = useCase();
  const [round, setRound] = useState(0);
  const [patient, setPatient] = useState<Patient | null>(null);
  const [match, setMatch] = useState<Match | null>(null);
  const [result, setResult] = useState<CalculationResponse | null>(null);
  const [lastPatient, setLastPatient] = useState<Patient | null>(null);

  const restart = () => {
    setPatient(null);
    setMatch(null);
    setResult(null);
    setCalculation(null);
    setRound((r) => r + 1);
  };
  const step = !patient ? 0 : !match ? 1 : !result ? 2 : 3;
  const steps = [t("flow.patient"), t("flow.protocol"), t("flow.dose"), t("flow.result")];
  const back = useCallback(() => {
    if (result) {
      setResult(null);
      setCalculation(null);
    } else if (match) setMatch(null);
    else if (patient) {
      setLastPatient(patient);
      setPatient(null);
    }
  }, [result, match, patient, setCalculation]);
  useEscapeBack(step > 0 ? back : null);

  return (
    <div key={round} className="flex flex-col gap-6">
      <div className="flex flex-col gap-4">
        <div className="print:hidden">
          <Stepper steps={steps} current={step} label={t("flow.steps")} />
        </div>
        <h1 className="text-3xl font-semibold sm:text-4xl">{t(`calculate.heading_${step}`)}</h1>
        {step < 3 && <KeyHints back={step > 0} />}
      </div>

      {patient && (
        <StepSummary onChange={restart} changeLabel={t("flow.change")}>
          <strong>{patient.medication.name}</strong>
          <Q q={{ value: patient.weight, unit: "kg" }} />
          {match && (
            <>
              <span className="text-muted-foreground">·</span>
              <span>
                {match.version.protocol_name} · {t("version_short", { number: match.version.number })}
              </span>
              {match.concentration && <Q q={match.concentration} />}
              {match.version.fictitious && <Badge variant="soft">{t("fictitious")}</Badge>}
            </>
          )}
        </StepSummary>
      )}

      {step === 0 && (
        <PatientStep initial={lastPatient} onNext={(medication, weight) => setPatient({ medication, weight })} />
      )}
      {step === 1 && patient && (
        <ProtocolStep medication={patient.medication} weight={patient.weight} onConfirm={setMatch} />
      )}
      {step === 2 && patient && match && (
        <DoseStep
          match={match}
          weight={patient.weight}
          onResult={(r) => {
            setResult(r);
            setCalculation(r.status === "ok" ? r : null);
          }}
        />
      )}
      {step === 3 && patient && match && result && (
        <ResultStep
          result={result}
          match={match}
          weight={patient.weight}
          onResult={(r) => {
            setResult(r);
            setCalculation(r.status === "ok" ? r : null);
          }}
          onChangeDose={() => {
            setResult(null);
            setCalculation(null);
          }}
          onNew={restart}
        />
      )}
    </div>
  );
}

function DoseStep({
  match,
  weight,
  onResult,
}: {
  match: Match;
  weight: string;
  onResult: (result: CalculationResponse) => void;
}) {
  const { t } = useTranslation();
  const version = match.version;
  const stocks = version.stock_solutions;
  const [stock, setStock] = useState(stocks[0]?.label ?? "");
  const [dose, setDose] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const calculate = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!dose || busy) return;
    setBusy(true);
    setError(null);
    try {
      onResult(
        await post<CalculationResponse>("/calculations", {
          version_id: version.version_id,
          weight: { value: weight, unit: "kg" },
          dose: { value: dose, unit: version.dose_unit },
          stock_label: stock || null,
        }),
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.code : "network");
      setBusy(false);
    }
  };

  return (
    <form className="flex flex-col gap-6" onSubmit={calculate}>
        {stocks.length > 1 && (
          <div className="flex flex-col gap-2">
          <div className="flex items-center gap-1 text-sm font-medium">
            {t("calculate.stock")}
            <Hint topic="stock" />
          </div>
          <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t("calculate.stock")}>
            {stocks.map((s) => (
              <button
                key={s.label}
                type="button"
                role="radio"
                aria-checked={stock === s.label}
                onClick={() => setStock(s.label)}
                className={
                  stock === s.label
                    ? "rounded-full bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
                    : "rounded-full border bg-card px-4 py-2 text-sm text-muted-foreground hover:text-foreground"
                }
              >
                {s.label}
              </button>
            ))}
          </div>
          </div>
        )}
        <QuantityField
          label={t("calculate.dose")}
          unit={version.dose_unit}
          name="dose"
          size="lg"
          autoFocus
          hint={t("calculate.dose_hint")}
          help="dose_unit"
          onValue={setDose}
        />
        <div>
          <Button type="submit" size="xl" disabled={!dose || busy}>
            {t("calculate.run")}
          </Button>
        </div>
        {error && (
          <Alert variant="destructive">
            <AlertDescription>{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</AlertDescription>
          </Alert>
        )}
    </form>
  );
}

function ResultStep({
  result,
  match,
  weight,
  onResult,
  onChangeDose,
  onNew,
}: {
  result: CalculationResponse;
  match: Match;
  weight: string;
  onResult: (result: CalculationResponse) => void;
  onChangeDose: () => void;
  onNew: () => void;
}) {
  const { t } = useTranslation();
  const router = useRouter();
  const locale = useLocale();

  if (result.status === "unavailable") {
    return (
      <div className="flex flex-col gap-4">
        <UnavailablePanel result={result} />
        <div>
          <Button variant="outline" size="lg" onClick={onNew}>
            {t("new_calculation")}
          </Button>
        </div>
      </div>
    );
  }
  if (result.status === "blocked") {
    return (
      <Card className="border-destructive/30">
        <CardContent className="flex flex-col gap-4">
          <h2 className="flex items-center gap-1 text-xl font-semibold">
            {t("result.blocked_title")}
            <Hint topic="unit_block" />
          </h2>
          <Findings findings={result.findings} only={["block", "warn"]} />
          <div>
            <Button autoFocus onClick={onChangeDose}>
              {t("result.change_dose")}
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  const r = result;
  return (
    <div className="flex flex-col gap-4" aria-live="polite">
      <Card className="gap-0 overflow-hidden py-0">
        <div className="bg-primary px-6 py-6 text-primary-foreground sm:px-8">
          <div className="flex items-center gap-1 text-xs font-medium uppercase tracking-[0.14em]">
            <span className="opacity-75">{t("result.pump")}</span>
            <Hint
              topic="pump_rate"
              className="text-primary-foreground/70 hover:bg-primary-foreground/15 hover:text-primary-foreground print:hidden"
            />
          </div>
          <div className="mt-1 font-mono text-5xl font-medium tracking-tight sm:text-6xl">
            <Q q={r.exact_rate.value} digits={6} />
          </div>
          <div className="mt-2 text-sm opacity-75">
            {t("result.for")} <Q q={r.dose} /> · <Q q={r.weight} />
          </div>
        </div>
        {r.preparation && (
          <div className="flex flex-col gap-4 px-6 py-6 sm:px-8">
            <div className="text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">
              {t("result.syringe")}
            </div>
            <PreparationSteps preparation={r.preparation} large />
            <p className="flex flex-wrap items-center gap-1 text-sm text-muted-foreground">
              {t("preparation.final_concentration")} <Q q={r.preparation.final_concentration} />
              <Hint topic="final_concentration" className="print:hidden" />
            </p>
          </div>
        )}
      </Card>

      <Findings findings={r.findings} only={["block", "warn"]} />

      <Accordion type="multiple" className="rounded-xl border bg-card px-5 print:hidden">
        <SettingCheck result={r} match={match} weight={weight} onResult={onResult} />
        <AccordionItem value="path">
          <AccordionTrigger>{t("result.path_title")}</AccordionTrigger>
          <AccordionContent>
            <CalculationPath derivation={r.exact_rate} />
          </AccordionContent>
        </AccordionItem>
        <AccordionItem value="details">
          <AccordionTrigger>{t("result.details_title")}</AccordionTrigger>
          <AccordionContent className="flex flex-col gap-4">
            <Facts
              rows={[
                [t("cross.protocol"), `${r.version.protocol_name} · ${t("version_short", { number: r.version.number })}`],
                [t("preparation.stock"), r.stock?.label ?? "—"],
                [t("preparation.drug_amount"), <Q key="a" q={r.preparation?.drug_amount} />],
                [t("preparation.final_volume"), <Q key="v" q={r.preparation?.final_volume} />],
                ...(r.preparation?.shelf_life_note
                  ? [[t("preparation.shelf_life"), r.preparation.shelf_life_note] as [string, string]]
                  : []),
                ...r.version.notes.map((n, i) => [i === 0 ? t("notes") : "", n] as [string, string]),
              ]}
            />
            <Findings findings={r.findings} only={["info"]} />
            <p className="text-xs text-muted-foreground">{t("result.disclaimer")}</p>
          </AccordionContent>
        </AccordionItem>
      </Accordion>

      <p className="hidden text-xs text-muted-foreground print:block">{t("result.disclaimer")}</p>

      <div className="flex flex-wrap items-center gap-2 print:hidden">
        <Button variant="outline" size="lg" onClick={() => router.push("/cross-check")}>
          {t("result.open_cross_check")}
        </Button>
        <Hint topic="cross_check" />
        <div className="flex gap-1 sm:ml-auto">
          <Button variant="ghost" size="lg" onClick={() => copyResult(r, t, locale)}>
            <CopyIcon />
            {t("result.copy")}
          </Button>
          <Button variant="ghost" size="lg" onClick={() => window.print()}>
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
 * Optional: what a pump setting really delivers. Kept out of the way until someone needs it,
 * typically when the exact rate has more decimals than the pump accepts.
 */
function SettingCheck({
  result,
  match,
  weight,
  onResult,
}: {
  result: CalculationOk;
  match: Match;
  weight: string;
  onResult: (result: CalculationResponse) => void;
}) {
  const { t } = useTranslation();
  const [setting, setSetting] = useState<string | null>(null);
  const check = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!setting) return;
    onResult(
      await post<CalculationResponse>("/calculations", {
        version_id: match.version.version_id,
        weight: { value: weight, unit: "kg" },
        dose: result.dose,
        stock_label: result.stock?.label ?? null,
        setting: { value: setting, unit: "ml/h" },
      }),
    );
  };
  return (
    <AccordionItem value="setting">
      <AccordionTrigger>
        <span className="flex flex-col gap-0.5">
          {t("result.setting_title")}
          <span className="text-xs font-normal text-muted-foreground">{t("result.setting_hint")}</span>
        </span>
      </AccordionTrigger>
      <AccordionContent className="flex flex-col gap-4">
        <form className="flex flex-wrap items-end gap-3" onSubmit={check}>
          <div className="w-56">
            <QuantityField
              label={t("calculate.setting")}
              unit="ml/h"
              name="setting"
              help="setting"
              onValue={setSetting}
            />
          </div>
          <Button type="submit" variant="secondary" size="lg" disabled={!setting}>
            {t("result.setting_run")}
          </Button>
        </form>
        {result.setting && result.dose_at_setting && (setting === null || sameDecimal(setting, result.setting.value)) && (
          <dl className="grid gap-4 rounded-lg bg-muted p-4 sm:grid-cols-3">
            <div>
              <dt className="text-xs text-muted-foreground">{t("result.setting")}</dt>
              <dd className="text-xl">
                <Q q={result.setting} />
              </dd>
            </div>
            <div>
              <dt className="text-xs text-muted-foreground">{t("result.dose_at_setting")}</dt>
              <dd className="text-xl">
                <Q q={result.dose_at_setting.value} />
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
        )}
        <p className="flex items-start gap-1 text-xs text-muted-foreground">
          <span>{t("result.no_rounding_note")}</span>
          <Hint topic="no_rounding" className="-mt-1" />
        </p>
      </AccordionContent>
    </AccordionItem>
  );
}

/** The essentials as plain text, in the order the second person checks them. */
async function copyResult(r: CalculationOk, t: (key: string, options?: Record<string, string>) => string, locale: Locale) {
  const q = (value: { value: string; unit: string }, digits = 4) =>
    `${formatDecimal(value.value, locale, digits)} ${value.unit}`;
  const lines = [
    `${r.version.protocol_name} · ${t("version_short", { number: String(r.version.number) })}${r.version.fictitious ? ` (${t("fictitious")})` : ""}`,
    `${t("calculate.dose")}: ${q(r.dose)} · ${t("weight")}: ${q(r.weight)}`,
    `${t("result.pump")}: ${q(r.exact_rate.value, 6)}`,
    ...(r.preparation
      ? [
          `${t("result.syringe")}:`,
          ...preparationLines(r.preparation, t, locale),
          `${t("preparation.final_concentration")}: ${q(r.preparation.final_concentration)}`,
        ]
      : []),
    ...r.findings
      .filter((f) => f.severity !== "info")
      .map((f) => {
        const params = Object.fromEntries(Object.entries(f.params).map(([k, v]) => [k, localizeNumbers(v, locale)]));
        return `! ${t(`findings.${f.code}`, { ...params, defaultValue: localizeNumbers(f.message, locale) })}`;
      }),
    t("result.disclaimer"),
  ];
  try {
    await navigator.clipboard.writeText(lines.join("\n"));
    toast.success(t("result.copied"));
  } catch {
    toast.error(t("result.copy_failed"));
  }
}
