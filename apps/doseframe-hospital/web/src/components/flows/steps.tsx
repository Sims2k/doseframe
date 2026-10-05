"use client";

import { ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Q, QuantityField } from "@/components/quantity";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { FieldContent, FieldLabel, FieldLegend, FieldSet, FieldTitle, Field } from "@/components/ui/field";
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Spinner } from "@/components/ui/spinner";
import { ApiError, api, type Match, post } from "@/lib/api";

export type Medication = { id: string; name: string };

function ErrorAlert({ code }: { code: string }) {
  const { t } = useTranslation();
  return (
    <Alert variant="destructive">
      <AlertDescription>{t(`errors.${code}`, { defaultValue: t("errors.generic") })}</AlertDescription>
    </Alert>
  );
}

/** Step 1: which medication, and the weight. Nothing else. */
export function PatientStep({ onNext }: { onNext: (medication: Medication, weight: string) => void }) {
  const { t } = useTranslation();
  const [medications, setMedications] = useState<Medication[] | null>(null);
  const [chosen, setChosen] = useState<string>("");
  const [weight, setWeight] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Medication[]>("/medications")
      .then(setMedications)
      .catch((e: unknown) => setError(e instanceof ApiError ? e.code : "network"));
  }, []);

  const medication = medications?.find((m) => m.id === chosen);
  return (
    <div className="flex flex-col gap-8">
      {error && <ErrorAlert code={error} />}
      <FieldSet>
        <FieldLegend variant="label">{t("medication")}</FieldLegend>
        {!medications && !error && <Spinner />}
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
        <QuantityField label={t("weight")} unit="kg" name="weight" onValue={setWeight} />
      </div>
      <div>
        <Button size="xl" disabled={!medication || !weight} onClick={() => medication && weight && onNext(medication, weight)}>
          {t("picker.find")}
          <ChevronRight aria-hidden />
        </Button>
      </div>
    </div>
  );
}

/** Step 2: the published versions for this weight. The person confirms one (ST-03). */
export function ProtocolStep({
  medication,
  weight,
  onConfirm,
}: {
  medication: Medication;
  weight: string;
  onConfirm: (match: Match) => void;
}) {
  const { t } = useTranslation();
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    post<{ matches: Match[] }>("/protocol-matches", {
      medication_id: medication.id,
      weight: { value: weight, unit: "kg" },
    })
      .then((r) => setMatches(r.matches))
      .catch((e: unknown) => setError(e instanceof ApiError ? e.code : "network"));
  }, [medication.id, weight]);

  if (error) return <ErrorAlert code={error} />;
  if (!matches) return <Spinner />;
  if (matches.length === 0) {
    return (
      <Alert variant="warning">
        <AlertDescription>{t("picker.none")}</AlertDescription>
      </Alert>
    );
  }
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">{t("picker.text")}</p>
      <ItemGroup className="gap-3">
        {matches.map((m) => (
          <Item key={m.version.version_id} variant="outline" className="bg-card p-5">
            <ItemContent>
              <ItemTitle className="font-serif text-lg">{m.version.protocol_name}</ItemTitle>
              <ItemDescription className="flex flex-wrap items-center gap-2">
                {t(`scheme.${m.version.scheme_kind}`)} · {t("version_short", { number: m.version.number })}
                {m.version.fictitious && <Badge variant="soft">{t("fictitious")}</Badge>}
                {m.version.review_overdue && <Badge variant="warning">{t("review_overdue")}</Badge>}
              </ItemDescription>
            </ItemContent>
            {m.concentration && (
              <div className="text-right">
                <div className="text-xs text-muted-foreground">{t("concentration")}</div>
                <Q q={m.concentration} className="text-lg font-medium" />
              </div>
            )}
            <ItemActions className="w-full sm:w-auto">
              <Button className="w-full sm:w-auto" onClick={() => onConfirm(m)}>
                {t("picker.confirm")}
              </Button>
            </ItemActions>
          </Item>
        ))}
      </ItemGroup>
    </div>
  );
}
