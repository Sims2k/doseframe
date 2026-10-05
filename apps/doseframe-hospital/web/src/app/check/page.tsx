"use client";

import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ProtocolPicker } from "@/components/flows/protocol-picker";
import { Percent, Q, QuantityField } from "@/components/quantity";
import { CalculationPath, ContextBar, Findings, UnavailablePanel } from "@/components/results";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, type Match, post, type ReverseCheckResponse } from "@/lib/api";

export default function CheckPage() {
  const [round, setRound] = useState(0);
  const { t } = useTranslation();
  const [confirmed, setConfirmed] = useState<{ match: Match; weight: string } | null>(null);
  const reset = () => {
    setConfirmed(null);
    setRound((r) => r + 1);
  };
  return (
    <div key={round} className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">{t("check.title")}</h1>
        <Button variant="ghost" onClick={reset}>
          {t("new_calculation")}
        </Button>
      </div>
      {!confirmed ? (
        <ProtocolPicker onConfirm={(match, weight) => setConfirmed({ match, weight })} />
      ) : (
        <RunningPump match={confirmed.match} weight={confirmed.weight} />
      )}
    </div>
  );
}

function RunningPump({ match, weight }: { match: Match; weight: string }) {
  const { t } = useTranslation();
  const version = match.version;
  const amountUnit = version.stock_solutions[0]?.strength.unit.split("/")[0] ?? "mg";
  const [rate, setRate] = useState<string | null>(null);
  const [amount, setAmount] = useState<string | null>(null);
  const [volume, setVolume] = useState<string | null>(null);
  const [prescribed, setPrescribed] = useState<string | null>(null);
  const [result, setResult] = useState<ReverseCheckResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const changed = (set: (v: string | null) => void) => (v: string | null) => {
    set(v);
    setResult(null);
  };

  const run = async () => {
    if (!rate) return;
    setError(null);
    try {
      setResult(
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
    <>
      <ContextBar version={version} weight={{ value: weight, unit: "kg" }} concentration={match.concentration} />
      <Card>
        <CardHeader>
          <CardTitle>{t("check.values_title")}</CardTitle>
          <CardDescription>{t("check.values_text")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <QuantityField label={t("check.rate")} unit="ml/h" name="rate" autoFocus onValue={changed(setRate)} />
            <QuantityField
              label={t("check.prescribed")}
              unit={version.dose_unit}
              name="prescribed"
              hint={t("optional")}
              onValue={changed(setPrescribed)}
            />
            <QuantityField
              label={t("check.label_amount")}
              unit={amountUnit}
              name="label_amount"
              hint={t("check.label_hint")}
              onValue={changed(setAmount)}
            />
            <QuantityField
              label={t("check.label_volume")}
              unit="ml"
              name="label_volume"
              hint={t("check.label_hint")}
              onValue={changed(setVolume)}
            />
          </div>
          <div>
            <Button size="lg" onClick={run} disabled={!rate}>
              {t("check.run")}
            </Button>
          </div>
          {error && <Alert variant="block">{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</Alert>}
        </CardContent>
      </Card>
      {result?.status === "unavailable" && <UnavailablePanel result={result} />}
      {result?.status === "blocked" && (
        <Card className="border-destructive/60">
          <CardHeader>
            <CardTitle>{t("result.blocked_title")}</CardTitle>
          </CardHeader>
          <CardContent>
            <Findings findings={result.findings} />
          </CardContent>
        </Card>
      )}
      {result?.status === "ok" && (
        <Card aria-live="polite">
          <CardHeader>
            <CardTitle>{t("check.result_title")}</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div className="rounded-lg bg-primary/5 p-4">
              <div className="text-sm text-muted-foreground">{t("check.delivered")}</div>
              <div className="text-3xl font-bold">
                <Q q={result.delivered_dose.value} digits={6} />
              </div>
              {result.prescribed_dose && (
                <div className="mt-1">
                  {t("check.compared")} <Q q={result.prescribed_dose} />: <Percent value={result.deviation_pct} />
                </div>
              )}
              <div className="mt-3">
                <CalculationPath derivation={result.delivered_dose} />
              </div>
            </div>
            <dl className="grid grid-cols-1 gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
              <dt className="text-muted-foreground">{t("check.concentration_used")}</dt>
              <dd>
                <Q q={result.concentration} /> ({t(`check.source_${result.concentration_source}`)})
              </dd>
              <dt className="text-muted-foreground">{t("check.protocol_concentration")}</dt>
              <dd>
                <Q q={result.protocol_concentration} />
              </dd>
              {result.implied_preparation_weight && (
                <>
                  <dt className="text-muted-foreground">{t("check.prepared_for")}</dt>
                  <dd>
                    <Q q={result.implied_preparation_weight} />
                  </dd>
                </>
              )}
            </dl>
            <Findings findings={result.findings} />
            <p className="text-xs text-muted-foreground">{t("result.disclaimer")}</p>
          </CardContent>
        </Card>
      )}
    </>
  );
}
