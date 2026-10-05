"use client";

import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ErrorAlert } from "@/components/error-alert";
import { BlockedCard, FlowHeader, FlowSummary, PatientStep, ProtocolStep } from "@/components/flows/steps";
import { useStepFlow } from "@/components/flows/use-step-flow";
import { Percent, Q, QuantityField } from "@/components/quantity";
import { CalculationPath, Facts, Findings, UnavailablePanel } from "@/components/results";
import { useEscapeBack } from "@/components/stepper";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { errorCode, type Match, post, type ReverseCheckResponse } from "@/lib/api";

/** Check a running perfusor: which dose does the child receive at the rate on the pump? */
export default function CheckPage() {
  const { t } = useTranslation();
  const flow = useStepFlow<ReverseCheckResponse>();
  const { step, patient, match, result } = flow;
  const steps = [t("flow.patient"), t("flow.protocol"), t("flow.pump"), t("flow.result")];
  useEscapeBack(step > 0 ? flow.back : null);

  return (
    <div key={flow.round} className="flex flex-col gap-6">
      <FlowHeader steps={steps} step={step} heading={t(`check.heading_${step}`)} />
      {patient && <FlowSummary patient={patient} match={match} onChange={flow.restart} />}
      {step === 0 && (
        <PatientStep
          initial={flow.lastPatient}
          onNext={(medication, weight) => flow.setPatient({ medication, weight })}
        />
      )}
      {step === 1 && patient && (
        <ProtocolStep medication={patient.medication} weight={patient.weight} onConfirm={flow.setMatch} />
      )}
      {step >= 2 && patient && match && <PumpStep match={match} weight={patient.weight} onResult={flow.setResult} />}
      {result && <CheckResult result={result} onNew={flow.restart} />}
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
  const [busy, setBusy] = useState(false);
  const changed = (set: (v: string | null) => void) => (v: string | null) => {
    set(v);
    onResult(null);
  };

  const run = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!rate || busy) return;
    setBusy(true);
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
      setError(errorCode(e));
    } finally {
      setBusy(false);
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
          <Button type="submit" size="xl" disabled={!rate || busy}>
            {t("check.run")}
          </Button>
        </div>
        {error && <ErrorAlert code={error} />}
    </form>
  );
}

function CheckResult({ result, onNew }: { result: ReverseCheckResponse; onNew: () => void }) {
  const { t } = useTranslation();
  if (result.status === "unavailable") return <UnavailablePanel result={result} />;
  if (result.status === "blocked") {
    return <BlockedCard findings={result.findings} />;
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
