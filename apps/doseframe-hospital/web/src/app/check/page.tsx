"use client";

import { useCallback, useState } from "react";
import { useTranslation } from "react-i18next";
import { type Medication, PatientStep, ProtocolStep } from "@/components/flows/steps";
import { Hint } from "@/components/hint";
import { Percent, Q, QuantityField } from "@/components/quantity";
import { CalculationPath, Facts, Findings, UnavailablePanel } from "@/components/results";
import { KeyHints, StepSummary, Stepper, useEscapeBack } from "@/components/stepper";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ApiError, type Match, post, type ReverseCheckResponse } from "@/lib/api";

type Patient = { medication: Medication; weight: string };

/** Check a running perfusor: which dose does the child receive at the rate on the pump? */
export default function CheckPage() {
  const { t } = useTranslation();
  const [round, setRound] = useState(0);
  const [patient, setPatient] = useState<Patient | null>(null);
  const [match, setMatch] = useState<Match | null>(null);
  const [result, setResult] = useState<ReverseCheckResponse | null>(null);
  const [lastPatient, setLastPatient] = useState<Patient | null>(null);
  const restart = () => {
    setPatient(null);
    setMatch(null);
    setResult(null);
    setRound((r) => r + 1);
  };
  const step = !patient ? 0 : !match ? 1 : !result ? 2 : 3;
  const steps = [t("flow.patient"), t("flow.protocol"), t("flow.pump"), t("flow.result")];
  const back = useCallback(() => {
    if (result) setResult(null);
    else if (match) setMatch(null);
    else if (patient) {
      setLastPatient(patient);
      setPatient(null);
    }
  }, [result, match, patient]);
  useEscapeBack(step > 0 ? back : null);

  return (
    <div key={round} className="flex flex-col gap-6">
      <div className="flex flex-col gap-4">
        <Stepper steps={steps} current={step} label={t("flow.steps")} />
        <h1 className="text-3xl font-semibold sm:text-4xl">{t(`check.heading_${step}`)}</h1>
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
      {step >= 2 && patient && match && (
        <PumpStep match={match} weight={patient.weight} onResult={setResult} />
      )}
      {result && <CheckResult result={result} onNew={restart} />}
    </div>
  );
}

function PumpStep({
  match,
  weight,
  onResult,
}: {
  match: Match;
  weight: string;
  onResult: (result: ReverseCheckResponse | null) => void;
}) {
  const { t } = useTranslation();
  const version = match.version;
  const amountUnit = version.stock_solutions[0]?.strength.unit.split("/")[0] ?? "mg";
  const [rate, setRate] = useState<string | null>(null);
  const [amount, setAmount] = useState<string | null>(null);
  const [volume, setVolume] = useState<string | null>(null);
  const [prescribed, setPrescribed] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const changed = (set: (v: string | null) => void) => (v: string | null) => {
    set(v);
    onResult(null);
  };

  const run = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!rate) return;
    setError(null);
    try {
      onResult(
        await post<ReverseCheckResponse>("/reverse-checks", {
          version_id: version.version_id,
          weight: { value: weight, unit: "kg" },
          rate: { value: rate, unit: "ml/h" },
          label_drug_amount: amount ? { value: amount, unit: amountUnit } : null,
          label_final_volume: volume ? { value: volume, unit: "ml" } : null,
          prescribed_dose: prescribed ? { value: prescribed, unit: version.dose_unit } : null,
        }),
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.code : "network");
    }
  };

  return (
    <form className="flex flex-col gap-6" onSubmit={run}>
        <QuantityField
          label={t("check.rate")}
          unit="ml/h"
          name="rate"
          size="lg"
          autoFocus
          help="running_rate"
          onValue={changed(setRate)}
        />
        <div className="max-w-sm">
          <QuantityField
            label={`${t("check.prescribed")} (${t("optional")})`}
            unit={version.dose_unit}
            name="prescribed"
            onValue={changed(setPrescribed)}
          />
        </div>
        <Accordion type="single" collapsible className="rounded-xl border bg-card px-5">
          <AccordionItem value="label">
            <AccordionTrigger>
              <span className="flex flex-col gap-0.5">
                {t("check.label_title")}
                <span className="text-xs font-normal text-muted-foreground">{t("check.label_hint")}</span>
              </span>
            </AccordionTrigger>
            <AccordionContent className="grid gap-4 sm:grid-cols-2">
              <QuantityField label={t("check.label_amount")} unit={amountUnit} name="label_amount" onValue={changed(setAmount)} />
              <QuantityField label={t("check.label_volume")} unit="ml" name="label_volume" onValue={changed(setVolume)} />
            </AccordionContent>
          </AccordionItem>
        </Accordion>
        <div>
          <Button type="submit" size="xl" disabled={!rate}>
            {t("check.run")}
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

function CheckResult({ result, onNew }: { result: ReverseCheckResponse; onNew: () => void }) {
  const { t } = useTranslation();
  if (result.status === "unavailable") return <UnavailablePanel result={result} />;
  if (result.status === "blocked") {
    return (
      <Card className="border-destructive/30">
        <CardContent className="flex flex-col gap-4">
          <h2 className="flex items-center gap-1 text-xl font-semibold">
            {t("result.blocked_title")}
            <Hint topic="unit_block" />
          </h2>
          <Findings findings={result.findings} only={["block", "warn"]} />
        </CardContent>
      </Card>
    );
  }
  return (
    <div className="flex flex-col gap-4" aria-live="polite">
      <Card className="border-primary bg-primary text-primary-foreground">
        <CardContent className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="font-sans text-xs font-medium uppercase tracking-[0.14em] opacity-75">{t("check.delivered")}</h2>
            <div className="mt-1 font-mono text-5xl font-medium tracking-tight">
              <Q q={result.delivered_dose.value} digits={6} />
            </div>
          </div>
          {result.prescribed_dose && (
            <div className="text-right">
              <div className="text-sm opacity-80">
                {t("check.compared")} <Q q={result.prescribed_dose} />
              </div>
              <div className="text-2xl font-semibold">
                <Percent value={result.deviation_pct} />
              </div>
            </div>
          )}
        </CardContent>
      </Card>
      <Findings findings={result.findings} only={["block", "warn"]} />
      <Accordion type="multiple" className="rounded-xl border bg-card px-5">
        <AccordionItem value="path">
          <AccordionTrigger>{t("result.path_title")}</AccordionTrigger>
          <AccordionContent>
            <CalculationPath derivation={result.delivered_dose} />
          </AccordionContent>
        </AccordionItem>
        <AccordionItem value="details">
          <AccordionTrigger>{t("result.details_title")}</AccordionTrigger>
          <AccordionContent className="flex flex-col gap-4">
            <Facts
              rows={[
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
            <Findings findings={result.findings} only={["info"]} />
            <p className="text-xs text-muted-foreground">{t("result.disclaimer")}</p>
          </AccordionContent>
        </AccordionItem>
      </Accordion>
      <div>
        <Button variant="ghost" size="lg" onClick={onNew}>
          {t("new_calculation")}
        </Button>
      </div>
    </div>
  );
}
