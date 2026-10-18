"use client";

import { CheckCircle2Icon, XCircleIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { ChoiceRow, type Ctx, QuantityRow } from "@/components/office/protocol-form-rows";
import { useLocale } from "@/components/providers";
import { Badge } from "@/components/ui/badge";
import type { Finding, Quantity } from "@/lib/api";
import { at, exact, type Obj } from "@/lib/json-path";
import { cn } from "@/lib/utils";

/** The live result of one reference case while a draft is edited. */
export type CaseResult = {
  direction: string;
  computed: Quantity | null;
  passed: boolean;
  error: string | null;
};
export type Evaluation = { submittable: boolean; findings: Finding[]; cases: CaseResult[] };

const DIRECTIONS = ["dose_to_rate", "rate_to_dose", "daily_dose_to_administration"] as const;

export function CasesSummary({ evaluation }: { evaluation: Evaluation }) {
  const { t } = useTranslation();
  const passed = evaluation.cases.filter((c) => c.passed).length;
  const all = evaluation.cases.length;
  return (
    <Badge variant={all > 0 && passed === all ? "success" : "destructive"}>
      {t("form.cases_passed", { passed: String(passed), all: String(all) })}
    </Badge>
  );
}

export function CaseEditor({ ctx, index, result }: { ctx: Ctx; index: number; result: CaseResult | undefined }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const path = ["reference_cases", index];
  const administration = at(ctx.value, [...path, "direction"]) === "daily_dose_to_administration";
  const stocks = (at(ctx.value, ["scheme", "stock_solutions"]) as Obj[] | undefined) ?? [];
  return (
    <div className="flex flex-col gap-3">
      <div className={cn("grid gap-3", ctx.readOnly ? "grid-cols-2" : "sm:grid-cols-2")}>
        <ChoiceRow
          ctx={ctx}
          path={[...path, "direction"]}
          options={DIRECTIONS.map((v) => ({ value: v, label: t(`form.direction.${v}`) }))}
          stacked
        />
        <QuantityRow ctx={ctx} path={[...path, "weight"]} stacked />
        <QuantityRow ctx={ctx} path={[...path, "input"]} stacked />
        <QuantityRow ctx={ctx} path={[...path, "expected"]} stacked />
        {administration && (
          <>
            <ChoiceRow
              ctx={ctx}
              path={[...path, "stock_label"]}
              options={stocks.map((s) => ({ value: String(s.label), label: String(s.label) }))}
              stacked
            />
            <QuantityRow ctx={ctx} path={[...path, "expected_volume"]} stacked />
          </>
        )}
      </div>
      {result && (
        <div
          className={cn(
            "flex flex-wrap items-center gap-2 rounded-md px-3 py-2 text-sm",
            result.passed ? "bg-success-soft text-success-foreground" : "bg-destructive/10 text-destructive",
          )}
        >
          {result.passed ? <CheckCircle2Icon className="size-4" /> : <XCircleIcon className="size-4" />}
          <span className="font-medium">{result.passed ? t("office.passed") : t("office.failed")}</span>
          <span className="opacity-80">
            · {t("office.computed")}:{" "}
            {result.computed ? (
              <span className="font-mono">
                {exact(result.computed.value, locale)} {result.computed.unit}
              </span>
            ) : (
              "—"
            )}
          </span>
          {result.error && <span className="opacity-80">· {result.error}</span>}
        </div>
      )}
    </div>
  );
}
