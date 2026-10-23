"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { ErrorAlert } from "@/components/error-alert";
import { Hint } from "@/components/hint";
import { useCase } from "@/components/providers";
import { Percent, Q, QuantityField } from "@/components/quantity";
import { BlockedCard } from "@/components/flows/steps";
import { DetailsFold, Findings, UnavailablePanel } from "@/components/results";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Empty, EmptyContent, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table";
import { type CalculationOk, errorCode, post, type ReverseCheckResponse } from "@/lib/api";
import { sameDecimal } from "@/lib/numbers";

/**
 * Everything on one screen, in the order a second person checks it (GK-01). The second person
 * types the rate they read on the pump themselves; a "confirm" button would not be an independent
 * check (GK-03). Nothing here is stored.
 */
export default function CrossCheckPage() {
  const { t } = useTranslation();
  const { calculation } = useCase();

  if (!calculation) {
    return (
      <Empty className="border border-dashed bg-card">
        <EmptyHeader>
          <EmptyTitle className="font-serif text-2xl">{t("cross.title")}</EmptyTitle>
          <EmptyDescription>{t("cross.empty")}</EmptyDescription>
        </EmptyHeader>
        <EmptyContent>
          <Link href="/calculate" className={buttonVariants({ size: "lg" })}>
            {t("nav.calculate")}
          </Link>
        </EmptyContent>
      </Empty>
    );
  }

  return <Countercheck key={JSON.stringify(calculation)} calculation={calculation} />;
}

/** A different case gets a fresh form; pending comparisons cannot survive an edit or unmount. */
function Countercheck({ calculation }: { calculation: CalculationOk }) {
  const { t } = useTranslation();
  const [readRate, setReadRate] = useState<string | null>(null);
  const [check, setCheck] = useState<ReverseCheckResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => pending.current?.abort(), []);

  const c = calculation;
  const expected = c.setting ?? c.exact_rate.value;
  const compare = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!readRate || busy) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setCheck(null);
    setError(null);
    try {
      const reply = await post<ReverseCheckResponse>("/reverse-checks", {
        version_id: c.version.version_id,
        weight: c.weight,
        rate: { value: readRate, unit: "ml/h" },
        prescribed_dose: c.dose,
      }, controller.signal);
      if (!controller.signal.aborted && pending.current === controller) setCheck(reply);
    } catch (e) {
      if (!controller.signal.aborted && pending.current === controller) setError(errorCode(e));
    } finally {
      if (pending.current === controller) {
        pending.current = null;
        setBusy(false);
      }
    }
  };
  const matches = readRate !== null && sameDecimal(readRate, expected.value);

  const rows: [string, React.ReactNode][] = [
    [t("medication"), c.version.medication_name],
    [t("cross.protocol"), c.version.protocol_name],
    [t("weight"), <Q key="w" q={c.weight} />],
    [t("cross.stock"), c.stock?.label ?? "—"],
    [t("preparation.drug_amount"), <Q key="a" q={c.preparation?.drug_amount} />],
    [t("preparation.final_volume"), <Q key="v" q={c.preparation?.final_volume} />],
    [t("preparation.final_concentration"), <Q key="c" q={c.preparation?.final_concentration} />],
    [t("calculate.dose"), <span key="d" data-testid="cross-dose"><Q q={c.dose} /></span>],
    [t("result.exact_rate"), <span key="r" data-testid="cross-rate"><Q q={c.exact_rate.value} digits={6} /></span>],
    [t("result.setting"), <Q key="s" q={c.setting} />],
    [t("result.dose_at_setting"), <Q key="ds" q={c.dose_at_setting?.value} />],
    [t("result.deviation"), <Percent key="p" value={c.deviation_pct} />],
  ];

  return (
    <div className="flex flex-col gap-5">
      <h1 className="flex items-center gap-1.5 text-3xl font-semibold sm:text-4xl">
        {t("cross.title")}
        <Hint topic="cross_check" className="size-8 [&_svg]:size-5" />
      </h1>
      {(!check || check.status === "ok") && <Card>
        <CardHeader>
          <CardTitle>{t("cross.values")}</CardTitle>
          <CardDescription>{t("cross.values_text")}</CardDescription>
        </CardHeader>
        <CardContent>
          <Table>
            <TableBody>
              {rows.map(([label, value], index) => (
                <TableRow key={label}>
                  <TableCell className="w-8 text-muted-foreground">{index + 1}</TableCell>
                  <TableCell className="font-medium">{label}</TableCell>
                  <TableCell>{value}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>}
      <DetailsFold>
        <p className="text-sm">
          {t("prepare.trace", { name: c.version.protocol_name, number: String(c.trace.version_number) })}
        </p>
      </DetailsFold>
      <Card>
        <CardHeader>
          <CardTitle>{t("cross.second_title")}</CardTitle>
          <CardDescription>{t("cross.second_text")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <form className="flex flex-col gap-4" onSubmit={compare}>
          <div className="max-w-sm">
            <QuantityField
              label={t("cross.read_rate")}
              unit="ml/h"
              name="read_rate"
              onValue={(v) => {
                pending.current?.abort();
                pending.current = null;
                setBusy(false);
                setReadRate(v);
                setCheck(null);
                setError(null);
              }}
            />
          </div>
          <div>
            <Button type="submit" disabled={!readRate || busy}>
              {t("cross.compare")}
            </Button>
          </div>
          </form>
          {error && <ErrorAlert code={error} />}
          {check?.status === "blocked" && <BlockedCard findings={check.findings} />}
          {check?.status === "unavailable" && <UnavailablePanel result={check} />}
          {check?.status === "ok" && <Findings findings={check.findings} only={["warn", "block"]} />}
          {check?.status === "ok" && readRate && (
            <Alert variant={matches ? "success" : "warning"}>
              <AlertTitle>{matches ? t("cross.same") : t("cross.different")}</AlertTitle>
              <AlertDescription>
                <span>
                  {t("cross.expected")} <Q q={expected} />
                </span>
                {check.status === "ok" && (
                  <span>
                    {t("check.delivered")}: <Q q={check.delivered_dose.value} /> (<Percent value={check.deviation_pct} />)
                  </span>
                )}
              </AlertDescription>
            </Alert>
          )}
          <p className="text-xs text-muted-foreground">{t("cross.not_stored")}</p>
        </CardContent>
      </Card>
    </div>
  );
}
