"use client";

import { CopyIcon, PrinterIcon, RotateCcwIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { ErrorAlert } from "@/components/error-alert";
import { BlockedCard, FlowHeader, FlowSummary, PatientStep, ProtocolStep } from "@/components/flows/steps";
import { useStepFlow } from "@/components/flows/use-step-flow";
import { Hint } from "@/components/hint";
import { useCase, useLocale } from "@/components/providers";
import { Percent, Q, QuantityField } from "@/components/quantity";
import {
  CalculationPath,
  Facts,
  findingText,
  Findings,
  PreparationSteps,
  preparationLines,
  UnavailablePanel,
} from "@/components/results";
import { useEscapeBack } from "@/components/stepper";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import {
  type CalculationOk,
  type CalculationResponse,
  errorCode,
  type Match,
  post,
  type Quantity,
} from "@/lib/api";
import { formatQuantity, type Locale, sameDecimal } from "@/lib/numbers";

/**
 * Prepare a new perfusor, one step at a time: patient, protocol, dose, result. Only the current
 * step is on the page; finished steps shrink to one line with a way back.
 */
export default function CalculatePage() {
  const { t } = useTranslation();
  const { setCalculation } = useCase();
  // The cross-check view shows the last usable result, and only while it is on screen.
  const share = useCallback(
    (r: CalculationResponse | null) => setCalculation(r?.status === "ok" ? r : null),
    [setCalculation],
  );
  const flow = useStepFlow<CalculationResponse>(share);
  const { step, patient, match, result } = flow;
  const steps = [t("flow.patient"), t("flow.protocol"), t("flow.dose"), t("flow.result")];
  useEscapeBack(step > 0 ? flow.back : null);

  return (
    <div key={flow.round} className="flex flex-col gap-6">
      <FlowHeader steps={steps} step={step} heading={t(`calculate.heading_${step}`)} />

      {patient && <FlowSummary patient={patient} match={match} showConcentration onChange={flow.restart} />}

      {step === 0 && (
        <PatientStep
          initial={flow.lastPatient}
          onNext={(medication, weight) => flow.setPatient({ medication, weight })}
        />
      )}
      {step === 1 && patient && (
        <ProtocolStep medication={patient.medication} weight={patient.weight} onConfirm={flow.setMatch} />
      )}
      {step === 2 && patient && match && <DoseStep match={match} weight={patient.weight} onResult={flow.setResult} />}
      {step === 3 && patient && match && result && (
        <ResultStep
          result={result}
          match={match}
          weight={patient.weight}
          onResult={flow.setResult}
          onChangeDose={() => flow.setResult(null)}
          onNew={flow.restart}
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
      setError(errorCode(e));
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
          <ToggleGroup
            type="single"
            spacing={2}
            className="flex-wrap"
            value={stock}
            // A stock solution stays chosen; clicking it again does not clear it.
            onValueChange={(v) => v && setStock(v)}
            aria-label={t("calculate.stock")}
          >
            {stocks.map((s) => (
              <ToggleGroupItem
                key={s.label}
                value={s.label}
                className="h-auto rounded-full border bg-card px-4 py-2 font-normal text-muted-foreground hover:bg-card hover:text-foreground data-[state=on]:border-primary data-[state=on]:bg-primary data-[state=on]:font-medium data-[state=on]:text-primary-foreground"
              >
                {s.label}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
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
        {error && <ErrorAlert code={error} />}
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
      <BlockedCard findings={result.findings}>
        <div>
          <Button autoFocus onClick={onChangeDose}>
            {t("result.change_dose")}
          </Button>
        </div>
      </BlockedCard>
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
        {r.suggested_setting && (
          <div className="flex flex-col gap-3 border-b px-6 py-5 sm:px-8">
            <div className="text-xs font-medium uppercase tracking-[0.14em] text-muted-foreground">
              {t("result.suggested")}
            </div>
            <SettingFigures setting={r.suggested_setting} dose={r.suggested_dose} deviation={r.suggested_deviation_pct} />
          </div>
        )}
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
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const check = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!setting || busy) return;
    setBusy(true);
    setError(null);
    try {
      onResult(
        await post<CalculationResponse>("/calculations", {
          version_id: match.version.version_id,
          weight: { value: weight, unit: "kg" },
          dose: result.dose,
          stock_label: result.stock?.label ?? null,
          setting: { value: setting, unit: "ml/h" },
        }),
      );
    } catch (e) {
      setError(errorCode(e));
    } finally {
      setBusy(false);
    }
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
          <Button type="submit" variant="secondary" size="lg" disabled={!setting || busy}>
            {t("result.setting_run")}
          </Button>
        </form>
        {error && <ErrorAlert code={error} />}
        {result.setting && result.dose_at_setting && (setting === null || sameDecimal(setting, result.setting.value)) && (
          <div className="rounded-lg bg-muted p-4">
            <SettingFigures setting={result.setting} dose={result.dose_at_setting.value} deviation={result.deviation_pct} />
          </div>
        )}
        {!result.suggested_setting && (
          <p className="flex items-start gap-1 text-xs text-muted-foreground">
            <span>{t("result.no_rounding_note")}</span>
            <Hint topic="no_rounding" className="-mt-1" />
          </p>
        )}
      </AccordionContent>
    </AccordionItem>
  );
}

/** A pump setting, the dose it really delivers, and how far that is from the prescription. */
function SettingFigures({
  setting,
  dose,
  deviation,
}: {
  setting: Quantity;
  dose: Quantity | null;
  deviation: string | null;
}) {
  const { t } = useTranslation();
  return (
    <dl className="grid gap-4 sm:grid-cols-3">
      <div>
        <dt className="text-xs text-muted-foreground">{t("result.setting")}</dt>
        <dd className="text-xl">
          <Q q={setting} />
        </dd>
      </div>
      <div>
        <dt className="text-xs text-muted-foreground">{t("result.dose_at_setting")}</dt>
        <dd className="text-xl">
          <Q q={dose} />
        </dd>
      </div>
      <div>
        <dt className="flex items-center gap-0.5 text-xs text-muted-foreground">
          {t("result.deviation")}
          <Hint topic="deviation" className="-my-1" />
        </dt>
        <dd className="text-xl">
          <Percent value={deviation} />
        </dd>
      </div>
    </dl>
  );
}
/** The essentials as plain text, in the order the second person checks them. */
async function copyResult(r: CalculationOk, t: (key: string, options?: Record<string, string>) => string, locale: Locale) {
  const q = (value: Quantity, digits = 4) => formatQuantity(value, locale, digits);
  const lines = [
    `${r.version.protocol_name} · ${t("version_short", { number: String(r.version.number) })}${r.version.fictitious ? ` (${t("fictitious")})` : ""}`,
    `${t("calculate.dose")}: ${q(r.dose)} · ${t("weight")}: ${q(r.weight)}`,
    `${t("result.pump")}: ${q(r.exact_rate.value, 6)}`,
    ...(r.suggested_setting ? [`${t("result.suggested")}: ${q(r.suggested_setting)}`] : []),
    ...(r.preparation
      ? [
          `${t("result.syringe")}:`,
          ...preparationLines(r.preparation, t, locale),
          `${t("preparation.final_concentration")}: ${q(r.preparation.final_concentration)}`,
        ]
      : []),
    ...r.findings
      .filter((f) => f.severity !== "info")
      .map((f) => `! ${findingText(f, t, locale)}`),
    t("result.disclaimer"),
  ];
  try {
    await navigator.clipboard.writeText(lines.join("\n"));
    toast.success(t("result.copied"));
  } catch {
    toast.error(t("result.copy_failed"));
  }
}
