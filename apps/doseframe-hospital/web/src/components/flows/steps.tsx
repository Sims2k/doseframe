"use client";

import { ChevronRight } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ErrorAlert } from "@/components/error-alert";
import { Hint } from "@/components/hint";
import { ProtocolName } from "@/components/protocol-name";
import { useCase, useLocale } from "@/components/providers";
import { Q, QuantityField } from "@/components/quantity";
import { Findings } from "@/components/results";
import { KeyHints, StepSummary, Stepper } from "@/components/stepper";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { FieldContent, FieldLabel, FieldLegend, FieldSet, FieldTitle, Field } from "@/components/ui/field";
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Spinner } from "@/components/ui/spinner";
import { api, errorCode, type Finding, type Match, post, type Quantity } from "@/lib/api";
import { formatDecimal } from "@/lib/numbers";

export type Medication = { id: string; name: string };
/** Keep the entered value and unit together; conversion belongs to the backend. */
export type Patient = { medication: Medication; weight: Quantity };

/** The stepper, the question of the current step, and the key reminder. */
export function FlowHeader({ steps, step, heading }: { steps: string[]; step: number; heading: string }) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-4">
      <div className="print:hidden">
        <Stepper steps={steps} current={step} label={t("flow.steps")} />
      </div>
      <h1 className="text-3xl font-semibold sm:text-4xl">{heading}</h1>
      {step < steps.length - 1 && <KeyHints back={step > 0} />}
    </div>
  );
}

/**
 * The patient and the confirmed protocol, in one line with a way back to the start. The protocol
 * shows its standard name and a small version badge (V3-12, replacing V2-08's name-only rule).
 */
export function FlowSummary({
  patient,
  match,
  weight,
  showConcentration,
  onChange,
}: {
  patient: Patient;
  match: Match | null;
  /** The weight as entered on a panel, when it can change there; `null` while it is invalid. */
  weight?: Quantity | null;
  showConcentration?: boolean;
  onChange: () => void;
}) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-3">
      <StepSummary onChange={onChange} changeLabel={t("flow.change")}>
        <strong>{patient.medication.name}</strong>
        <Q q={weight === undefined ? patient.weight : weight} />
        {match && (
          <>
            <span className="text-muted-foreground">·</span>
            <ProtocolName version={match.version} />
            {showConcentration && match.concentration && <Q q={match.concentration} />}
            {match.version.fictitious && <Badge variant="soft">{t("fictitious")}</Badge>}
          </>
        )}
      </StepSummary>
      {match?.version.review_overdue && (
        <Alert variant="warning">
          <AlertDescription>{t("review_in_progress")}</AlertDescription>
        </Alert>
      )}
    </div>
  );
}

/** A blocked result: no numbers, only what to check. */
export function BlockedCard({
  findings,
  scope,
  children,
}: {
  findings: Finding[];
  scope?: "single";
  children?: ReactNode;
}) {
  const { t } = useTranslation();
  return (
    <Card className="border-destructive/30" data-testid="findings">
      <CardContent className="flex flex-col gap-4">
        <h2 className="flex items-center gap-1 text-xl font-semibold">
          {t("result.blocked_title")}
          <Hint topic="unit_block" />
        </h2>
        <Findings findings={findings} only={["block", "warn"]} scope={scope} />
        {children}
      </CardContent>
    </Card>
  );
}

/** Step 1: which medication, and the weight. Nothing else. */
export function PatientStep({
  onNext,
  initial,
}: {
  onNext: (medication: Medication, weight: Quantity) => void;
  /** What was entered before stepping back. */
  initial?: Patient | null;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const { setCalculation } = useCase();
  const [medications, setMedications] = useState<Medication[] | null>(null);
  const [chosen, setChosen] = useState<string>(initial?.medication.id ?? "");
  const [weight, setWeight] = useState<string | null>(initial?.weight.value ?? null);
  const [weightUnit, setWeightUnit] = useState(initial?.weight.unit ?? "kg");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setCalculation(null);
    api<Medication[]>("/medications")
      .then(setMedications)
      .catch((e: unknown) => setError(errorCode(e)));
  }, [setCalculation]);

  const medication = medications?.find((m) => m.id === chosen);
  return (
    <form
      className="flex flex-col gap-8"
      onSubmit={(event) => {
        event.preventDefault();
        if (medication && weight) onNext(medication, { value: weight, unit: weightUnit });
      }}
    >
      {error && <ErrorAlert code={error} />}
      <FieldSet>
        <FieldLegend variant="label">{t("medication")}</FieldLegend>
        {!medications && !error && <Spinner aria-label={t("loading")} />}
        <RadioGroup value={chosen} onValueChange={setChosen} className="grid gap-3 sm:grid-cols-2">
          {medications?.map((m) => (
            <FieldLabel key={m.id} htmlFor={`med-${m.id}`} className="bg-card">
              <Field orientation="horizontal">
                <FieldContent>
                  <FieldTitle className="text-base">{m.name}</FieldTitle>
                </FieldContent>
                <RadioGroupItem value={m.id} id={`med-${m.id}`} aria-label={m.name} />
              </Field>
            </FieldLabel>
          ))}
        </RadioGroup>
      </FieldSet>
      <div className="max-w-xs">
        <QuantityField
          label={t("weight")}
          unit={weightUnit}
          units={{ default: "kg", usual: ["g"], more: [] }}
          onUnit={setWeightUnit}
          name="weight"
          help="weight"
          initial={initial ? formatDecimal(initial.weight.value, locale, 34) : ""}
          autoFocus={Boolean(initial)}
          onValue={setWeight}
        />
      </div>
      <div>
        <Button type="submit" size="xl" disabled={!medication || !weight}>
          {t("picker.find")}
          <ChevronRight aria-hidden />
        </Button>
      </div>
    </form>
  );
}

/**
 * Step 2: the published versions for this weight, by name. The person confirms one (ST-03); the
 * choice goes into the in-memory case, never into the address bar (P-01).
 */
export function ProtocolStep({
  medication,
  weight,
  onConfirm,
}: {
  medication: Medication;
  weight: Quantity;
  onConfirm: (match: Match) => void;
}) {
  const { t } = useTranslation();
  const { setRoute } = useCase();
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    post<{ matches: Match[] }>("/protocol-matches", {
      medication_id: medication.id,
      weight,
    })
      .then((r) => setMatches(r.matches))
      .catch((e: unknown) => setError(errorCode(e)));
  }, [medication.id, weight]);

  if (error) return <ErrorAlert code={error} />;
  if (!matches) return <Spinner aria-label={t("loading")} />;
  if (matches.length === 0) {
    return (
      <Alert variant="warning">
        <AlertDescription>{t("picker.none")}</AlertDescription>
      </Alert>
    );
  }
  return (
    <div className="flex flex-col gap-3">
      <p className="flex items-start gap-1 text-sm text-muted-foreground">
        <span>{t("picker.text")}</span>
        <Hint topic="version" className="-mt-0.5" />
      </p>
      <ItemGroup className="gap-3">
        {matches.map((m, index) => (
          <Item key={m.version.version_id} variant="outline" className="bg-card p-5">
            <ItemContent>
              <ItemTitle className="font-serif text-lg">
                <ProtocolName version={m.version} stacked />
              </ItemTitle>
              <ItemDescription className="flex flex-wrap items-center gap-2">
                {t(`scheme.${m.version.scheme_kind}`)}
                {m.workflow === "single_dose" && <Badge variant="outline">{t("single_dose")}</Badge>}
                {m.version.fictitious && <Badge variant="soft">{t("fictitious")}</Badge>}
                {m.version.review_overdue && <Badge variant="warning">{t("review_in_progress_short")}</Badge>}
              </ItemDescription>
            </ItemContent>
            {m.concentration && (
              <div className="text-right">
                <div className="text-xs text-muted-foreground">{t("concentration")}</div>
                <Q q={m.concentration} className="text-lg font-medium" />
              </div>
            )}
            <ItemActions className="w-full sm:w-auto">
              <Button className="w-full sm:w-auto" autoFocus={index === 0} onClick={() => {
                  setRoute({
                    versionId: m.version.version_id,
                    weight,
                    workflow: m.workflow,
                  });
                  onConfirm(m);
                }}>
                {t("picker.confirm")}
              </Button>
            </ItemActions>
          </Item>
        ))}
      </ItemGroup>
    </div>
  );
}
