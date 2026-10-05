"use client";

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Q, QuantityField } from "@/components/quantity";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ApiError, api, type Match, post } from "@/lib/api";
import { cn } from "@/lib/utils";

export type Medication = { id: string; name: string };

/** Step 1: which medication, and the weight. Nothing else. */
export function PatientStep({ onNext }: { onNext: (medication: Medication, weight: string) => void }) {
  const { t } = useTranslation();
  const [medications, setMedications] = useState<Medication[] | null>(null);
  const [chosen, setChosen] = useState<Medication | null>(null);
  const [weight, setWeight] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Medication[]>("/medications")
      .then(setMedications)
      .catch((e: unknown) => setError(e instanceof ApiError ? e.code : "network"));
  }, []);

  return (
    <div className="flex flex-col gap-6">
      {error && <Alert variant="block">{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</Alert>}
      <fieldset className="flex flex-col gap-3">
        <legend className="mb-3 text-sm font-medium text-muted-foreground">{t("medication")}</legend>
        <div className="grid gap-3 sm:grid-cols-3">
          {medications?.map((m) => (
            <button
              key={m.id}
              type="button"
              aria-pressed={chosen?.id === m.id}
              onClick={() => setChosen(m)}
              className={cn(
                "rounded-2xl border bg-card px-4 py-4 text-left font-semibold shadow-[0_1px_3px_rgba(16,25,24,0.06)] transition",
                chosen?.id === m.id
                  ? "border-primary ring-2 ring-primary/30"
                  : "border-border/70 hover:border-primary/40",
              )}
            >
              {m.name}
            </button>
          ))}
        </div>
      </fieldset>
      <div className="max-w-xs">
        <QuantityField label={t("weight")} unit="kg" name="weight" onValue={setWeight} />
      </div>
      <div>
        <Button size="lg" disabled={!chosen || !weight} onClick={() => chosen && weight && onNext(chosen, weight)}>
          {t("picker.find")}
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

  if (error) return <Alert variant="block">{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</Alert>;
  if (!matches) return null;
  if (matches.length === 0) return <Alert variant="warn">{t("picker.none")}</Alert>;
  return (
    <ul className="flex flex-col gap-3">
      {matches.map((m) => (
        <li
          key={m.version.version_id}
          className="flex flex-wrap items-center gap-4 rounded-2xl border border-border/70 bg-card p-5 shadow-[0_1px_3px_rgba(16,25,24,0.06)]"
        >
          <div className="flex flex-1 flex-col gap-1">
            <span className="text-lg font-semibold tracking-tight">{m.version.protocol_name}</span>
            <span className="text-sm text-muted-foreground">
              {t(`scheme.${m.version.scheme_kind}`)} · {t("version_short", { number: m.version.number })}
            </span>
            <span className="flex gap-2 pt-1">
              {m.version.fictitious && <Badge variant="block">{t("fictitious")}</Badge>}
              {m.version.review_overdue && <Badge variant="warn">{t("review_overdue")}</Badge>}
            </span>
          </div>
          {m.concentration && (
            <div className="text-right">
              <div className="text-xs text-muted-foreground">{t("concentration")}</div>
              <div className="text-xl font-semibold">
                <Q q={m.concentration} />
              </div>
            </div>
          )}
          <Button onClick={() => onConfirm(m)}>{t("picker.confirm")}</Button>
        </li>
      ))}
    </ul>
  );
}
