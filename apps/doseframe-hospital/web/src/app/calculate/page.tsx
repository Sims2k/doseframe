"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ProtocolPicker } from "@/components/flows/protocol-picker";
import { useCase, useLocale } from "@/components/providers";
import { Percent, Q, QuantityField } from "@/components/quantity";
import {
  CalculationPath,
  ContextBar,
  Findings,
  PreparationView,
  UnavailablePanel,
} from "@/components/results";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, NativeSelect } from "@/components/ui/input";
import { ApiError, type CalculationResponse, type Match, post } from "@/lib/api";
import { formatDecimal } from "@/lib/numbers";

export default function CalculatePage() {
  const [round, setRound] = useState(0);
  return <Flow key={round} onNew={() => setRound((r) => r + 1)} />;
}

function Flow({ onNew }: { onNew: () => void }) {
  const { t } = useTranslation();
  const [confirmed, setConfirmed] = useState<{ match: Match; weight: string } | null>(null);
  const { setCalculation } = useCase();

  const newCalculation = () => {
    setCalculation(null);
    onNew();
  };

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-2xl font-bold">{t("calculate.title")}</h1>
        <Button variant="ghost" onClick={newCalculation}>
          {t("new_calculation")}
        </Button>
      </div>
      {!confirmed ? (
        <ProtocolPicker onConfirm={(match, weight) => setConfirmed({ match, weight })} />
      ) : (
        <DoseStep match={confirmed.match} weight={confirmed.weight} onChangeProtocol={newCalculation} />
      )}
    </div>
  );
}

function DoseStep({
  match,
  weight,
  onChangeProtocol,
}: {
  match: Match;
  weight: string;
  onChangeProtocol: () => void;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const router = useRouter();
  const { setCalculation } = useCase();
  const version = match.version;
  const stocks = version.stock_solutions;
  const [stock, setStock] = useState(stocks[0]?.label ?? "");
  const [dose, setDose] = useState<string | null>(null);
  const [setting, setSetting] = useState<string | null>(null);
  const [result, setResult] = useState<CalculationResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Any change makes the previous result invalid at once (UX-05).
  const invalidate = () => {
    setResult(null);
    setCalculation(null);
  };

  const calculate = async () => {
    if (!dose) return;
    setBusy(true);
    setError(null);
    try {
      const response = await post<CalculationResponse>("/calculations", {
        version_id: version.version_id,
        weight: { value: weight, unit: "kg" },
        dose: { value: dose, unit: version.dose_unit },
        stock_label: stock || null,
        setting: setting ? { value: setting, unit: "ml/h" } : null,
      });
      setResult(response);
      setCalculation(response.status === "ok" ? response : null);
    } catch (e) {
      setError(e instanceof ApiError ? e.code : "network");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <ContextBar version={version} weight={{ value: weight, unit: "kg" }} concentration={match.concentration} />
      <Card>
        <CardHeader>
          <CardTitle>{t("calculate.dose_title")}</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="grid gap-4 sm:grid-cols-2">
            {stocks.length > 1 && (
              <div className="flex flex-col gap-1.5 sm:col-span-2">
                <Label htmlFor="stock">{t("calculate.stock")}</Label>
                <NativeSelect
                  id="stock"
                  value={stock}
                  onChange={(e) => {
                    setStock(e.target.value);
                    invalidate();
                  }}
                >
                  {stocks.map((s) => (
                    <option key={s.label} value={s.label}>
                      {s.label}
                    </option>
                  ))}
                </NativeSelect>
              </div>
            )}
            <QuantityField
              label={t("calculate.dose")}
              unit={version.dose_unit}
              name="dose"
              autoFocus
              hint={t("calculate.dose_hint")}
              onValue={(v) => {
                setDose(v);
                invalidate();
              }}
            />
            <QuantityField
              label={t("calculate.setting")}
              unit="ml/h"
              name="setting"
              hint={t("calculate.setting_hint")}
              onValue={(v) => {
                setSetting(v);
                invalidate();
              }}
            />
          </div>
          {dose && (
            <div className="rounded-lg border-2 border-primary/40 bg-primary/5 p-4 text-center" aria-live="polite">
              <div className="text-sm text-muted-foreground">{t("calculate.read_back")}</div>
              <div className="font-mono text-3xl font-bold">
                {formatDecimal(dose, locale, 8)} {version.dose_unit}
              </div>
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <Button size="lg" onClick={calculate} disabled={!dose || busy}>
              {t("calculate.run")}
            </Button>
            <Button variant="ghost" onClick={onChangeProtocol}>
              {t("calculate.change_protocol")}
            </Button>
          </div>
          {error && <Alert variant="block">{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</Alert>}
        </CardContent>
      </Card>
      {result && <ResultView result={result} onCrossCheck={() => router.push("/cross-check")} />}
      {version.notes.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t("notes")}</CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="list-disc pl-5 text-sm">
              {version.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </>
  );
}

function ResultView({ result, onCrossCheck }: { result: CalculationResponse; onCrossCheck: () => void }) {
  const { t } = useTranslation();
  if (result.status === "unavailable") return <UnavailablePanel result={result} />;
  if (result.status === "blocked") {
    return (
      <Card className="border-destructive/60">
        <CardHeader>
          <CardTitle>{t("result.blocked_title")}</CardTitle>
        </CardHeader>
        <CardContent>
          <Findings findings={result.findings} />
        </CardContent>
      </Card>
    );
  }
  return (
    <Card aria-live="polite">
      <CardHeader>
        <CardTitle>{t("result.title")}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        {result.preparation && (
          <section>
            <h3 className="mb-2 font-semibold">{t("result.preparation")}</h3>
            <PreparationView preparation={result.preparation} />
          </section>
        )}
        <section className="rounded-lg bg-primary/5 p-4">
          <div className="text-sm text-muted-foreground">{t("result.exact_rate")}</div>
          <div className="text-3xl font-bold">
            <Q q={result.exact_rate.value} digits={6} />
          </div>
          <div className="mt-3">
            <CalculationPath derivation={result.exact_rate} />
          </div>
        </section>
        {result.suggested_setting && (
          <section className="rounded-lg border p-4">
            <div className="text-sm text-muted-foreground">{t("result.suggested")}</div>
            <div className="text-xl font-semibold">
              <Q q={result.suggested_setting} />
            </div>
            <div className="text-sm">
              {t("result.dose_at_setting")}: <Q q={result.suggested_dose} /> ({t("result.deviation")}{" "}
              <Percent value={result.suggested_deviation_pct} />)
            </div>
          </section>
        )}
        {result.setting && result.dose_at_setting && (
          <section className="rounded-lg border border-warn/50 bg-warn/5 p-4">
            <div className="grid gap-2 sm:grid-cols-3">
              <div>
                <div className="text-sm text-muted-foreground">{t("result.setting")}</div>
                <div className="text-xl font-semibold">
                  <Q q={result.setting} />
                </div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground">{t("result.dose_at_setting")}</div>
                <div className="text-xl font-semibold">
                  <Q q={result.dose_at_setting.value} />
                </div>
              </div>
              <div>
                <div className="text-sm text-muted-foreground">{t("result.deviation")}</div>
                <div className="text-xl font-semibold">
                  <Percent value={result.deviation_pct} />
                </div>
              </div>
            </div>
            <p className="mt-2 text-sm">{t("result.no_rounding_note")}</p>
          </section>
        )}
        <Findings findings={result.findings} />
        <p className="text-xs text-muted-foreground">{t("result.disclaimer")}</p>
        <div>
          <Button variant="outline" onClick={onCrossCheck}>
            {t("result.open_cross_check")}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
