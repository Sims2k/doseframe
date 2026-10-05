"use client";

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Q, QuantityField } from "@/components/quantity";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, NativeSelect } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Alert } from "@/components/ui/alert";
import { ApiError, api, post, type Match } from "@/lib/api";

type Medication = { id: string; name: string };

/**
 * Step 1 of both bedside flows: medication and weight, then the person confirms one published
 * version. The tool lists matching versions but never chooses for the person (ST-03).
 */
export function ProtocolPicker({
  onConfirm,
}: {
  onConfirm: (match: Match, weight: string) => void;
}) {
  const { t } = useTranslation();
  const [medications, setMedications] = useState<Medication[] | null>(null);
  const [medicationId, setMedicationId] = useState("");
  const [weight, setWeight] = useState<string | null>(null);
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Medication[]>("/medications")
      .then(setMedications)
      .catch((e: unknown) => setError(e instanceof ApiError ? e.code : "network"));
  }, []);

  const find = async () => {
    if (!medicationId || !weight) return;
    setError(null);
    try {
      const body = { medication_id: medicationId, weight: { value: weight, unit: "kg" } };
      const result = await post<{ matches: Match[] }>("/protocol-matches", body);
      setMatches(result.matches);
    } catch (e) {
      setError(e instanceof ApiError ? e.code : "network");
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("picker.title")}</CardTitle>
        <CardDescription>{t("picker.text")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {error && <Alert variant="block">{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</Alert>}
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="medication">{t("medication")}</Label>
            <NativeSelect
              id="medication"
              value={medicationId}
              onChange={(e) => {
                setMedicationId(e.target.value);
                setMatches(null);
              }}
            >
              <option value="">{t("picker.choose")}</option>
              {medications?.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </NativeSelect>
          </div>
          <QuantityField
            label={t("weight")}
            unit="kg"
            name="weight"
            onValue={(v) => {
              setWeight(v);
              setMatches(null);
            }}
          />
        </div>
        <div>
          <Button type="button" onClick={find} disabled={!medicationId || !weight}>
            {t("picker.find")}
          </Button>
        </div>
        {matches && matches.length === 0 && <Alert variant="warn">{t("picker.none")}</Alert>}
        {matches && matches.length > 0 && (
          <ul className="flex flex-col gap-2">
            {matches.map((m) => (
              <li
                key={m.version.version_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3"
              >
                <div className="flex flex-col gap-1">
                  <span className="font-semibold">
                    {m.version.protocol_name} · {t("version_short", { number: m.version.number })}
                  </span>
                  <span className="text-sm text-muted-foreground">
                    {t(`scheme.${m.version.scheme_kind}`)}
                    {m.concentration && (
                      <>
                        {" · "}
                        {t("concentration")} <Q q={m.concentration} />
                      </>
                    )}
                    {m.reference_dose && (
                      <>
                        {" · "}
                        {t("picker.reference")} <Q q={m.reference_dose} />
                      </>
                    )}
                  </span>
                  <span className="flex gap-2">
                    {m.version.fictitious && <Badge variant="block">{t("fictitious")}</Badge>}
                    {m.version.review_overdue && <Badge variant="warn">{t("review_overdue")}</Badge>}
                  </span>
                </div>
                <Button type="button" variant="outline" onClick={() => weight && onConfirm(m, weight)}>
                  {t("picker.confirm")}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
