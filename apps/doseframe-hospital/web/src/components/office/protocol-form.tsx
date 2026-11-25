"use client";

import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Hint } from "@/components/hint";
import {
  ChoiceRow,
  type Ctx,
  DateRow,
  ListRow,
  NumberRow,
  QuantityRow,
  SwitchRow,
  TextRow,
  UsualUnitsRow,
} from "@/components/office/protocol-form-rows";
import { CaseEditor, CasesSummary, type Evaluation } from "@/components/office/reference-cases";
import { Findings } from "@/components/results";
import { Badge } from "@/components/ui/badge";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { HintTopic } from "@/lib/hints";
import { at, isQuantity, type Json, type Obj, type Path, setAt } from "@/lib/json-path";
import { cn } from "@/lib/utils";

export type { CaseResult, Evaluation } from "@/components/office/reference-cases";
export type { Json } from "@/lib/json-path";

/**
 * Protocol content, shown and edited in sections that match how a protocol is read: who it is
 * for, how the syringe is prepared, the limits, the reference cases, the pump, the notes. A
 * published version reads as values; a draft shows inputs. Fields that differ from the version
 * a draft is based on are marked, so a review looks only at real changes.
 */
export type DeviceProfile = { id: string; name: string };

const OPTIONAL_QUANTITIES = new Set(["lower", "upper", "reference_rate", "step_size", "low_rate_warning_below"]);
const TARGETS = ["dose", "rate", "withdrawal_volume", "setting"] as const;
const SEVERITIES = [2, 3] as const;
const ROUNDING = ["none", "nearest_pump_step", "nearest_step"] as const;
const SECTION_KEYS = new Set([
  "weight_scope",
  "dose_unit",
  "scheme",
  "limits",
  "reference_cases",
  "rounding_policy_key",
  "max_rounding_deviation_pct",
  "usual_dose_units",
  "device_profile_id",
  "notes",
  "source",
  "review_due",
  "fictitious",
]);

export function ProtocolForm({
  value,
  base,
  onChange,
  readOnly,
  evaluation,
  devices,
}: {
  value: Json;
  base: Json | undefined;
  onChange: (next: Json) => void;
  readOnly: boolean;
  evaluation: Evaluation | null;
  devices: DeviceProfile[];
}) {
  const { t } = useTranslation();
  const ctx: Ctx = {
    value,
    base,
    readOnly,
    changed: (path) => base !== undefined && JSON.stringify(at(value, path) ?? null) !== JSON.stringify(at(base, path) ?? null),
    set: (path, next) => onChange(setAt(value, path, next)),
  };
  const scheme = (at(value, ["scheme"]) ?? {}) as Obj;
  const singleDose = scheme.kind === "single_dose";
  const schemeKeys = Object.keys(scheme).filter((k) => k !== "kind" && k !== "stock_solutions");
  const others = value && typeof value === "object" && !Array.isArray(value)
    ? Object.keys(value).filter((k) => !SECTION_KEYS.has(k))
    : [];

  return (
    <div className="flex flex-col gap-4">
      <Section ctx={ctx} title={t("form.scope")} description={t("form.scope_text")} paths={[["weight_scope"], ["dose_unit"], ["usual_dose_units"]]} hint="weight">
        <QuantityRow ctx={ctx} path={["weight_scope", "lower"]} optional />
        <QuantityRow ctx={ctx} path={["weight_scope", "upper"]} optional />
        <TextRow ctx={ctx} path={["dose_unit"]} mono hint="dose_unit" />
        <UsualUnitsRow ctx={ctx} path={["usual_dose_units"]} doseUnit={String(at(value, ["dose_unit"]) ?? "")} />
      </Section>

      <Section
        ctx={ctx}
        title={t("form.preparation")}
        description={t("form.preparation_text")}
        paths={[["scheme"]]}
        action={<Badge variant="secondary">{t(`scheme.${String(scheme.kind)}`)}</Badge>}
      >
        {schemeKeys.map((key) => {
          const path = ["scheme", key];
          const item = scheme[key];
          if (key === "doses_per_day") return <NumberRow key={key} ctx={ctx} path={path} integer />;
          if (isQuantity(item) || (item === null && OPTIONAL_QUANTITIES.has(key))) {
            return <QuantityRow key={key} ctx={ctx} path={path} optional={OPTIONAL_QUANTITIES.has(key)} />;
          }
          return (
            <TextRow
              key={key}
              ctx={ctx}
              path={path}
              optional={item === null || key === "concentration_unit" || key === "shelf_life_note"}
              mono={key.endsWith("_unit")}
            />
          );
        })}
        <ListRow
          ctx={ctx}
          path={["scheme", "stock_solutions"]}
          hint="stock"
          blank={{ label: "", strength: { value: "1", unit: "mg/ml" } }}
          render={(i) => (
            <div className={cn("grid gap-3", ctx.readOnly ? "grid-cols-2" : "sm:grid-cols-2")}>
              <TextRow ctx={ctx} path={["scheme", "stock_solutions", i, "label"]} stacked />
              <QuantityRow ctx={ctx} path={["scheme", "stock_solutions", i, "strength"]} stacked />
            </div>
          )}
        />
      </Section>

      <Section ctx={ctx} title={t("fields.limits")} description={t("form.limits_text")} paths={[["limits"]]} hint="limits">
        <ListRow
          ctx={ctx}
          path={["limits"]}
          bare
          blank={{ target: "dose", severity: 2, justification: "", lower: null, upper: null }}
          empty={t("form.no_limits")}
          render={(i) => (
            <div className={cn("grid gap-3", ctx.readOnly ? "grid-cols-2" : "sm:grid-cols-2")}>
              <ChoiceRow
                ctx={ctx}
                path={["limits", i, "target"]}
                options={TARGETS.map((v) => ({ value: v, label: t(`form.target.${v}`) }))}
                stacked
              />
              <ChoiceRow
                ctx={ctx}
                path={["limits", i, "severity"]}
                options={SEVERITIES.map((v) => ({ value: v, label: t(`form.severity.${v}`) }))}
                stacked
                badge
              />
              <QuantityRow ctx={ctx} path={["limits", i, "lower"]} optional stacked />
              <QuantityRow ctx={ctx} path={["limits", i, "upper"]} optional stacked />
              <TextRow ctx={ctx} path={["limits", i, "justification"]} stacked className={ctx.readOnly ? "col-span-2" : "sm:col-span-2"} />
            </div>
          )}
        />
      </Section>

      <Section
        ctx={ctx}
        title={t("fields.reference_cases")}
        description={t("office.reference_cases_text")}
        paths={[["reference_cases"]]}
        hint="reference_cases"
        action={evaluation && <CasesSummary evaluation={evaluation} />}
      >
        <ListRow
          ctx={ctx}
          path={["reference_cases"]}
          bare
          blank={{
            direction: "dose_to_rate",
            weight: { value: "1", unit: "kg" },
            input: { value: "1", unit: String(at(value, ["dose_unit"]) ?? "") },
            expected: { value: "1", unit: "ml/h" },
          }}
          render={(i) => <CaseEditor ctx={ctx} index={i} result={evaluation?.cases[i]} />}
        />
        {evaluation && evaluation.findings.length > 0 && <Findings findings={evaluation.findings} />}
      </Section>

      <Section
        ctx={ctx}
        title={t("form.pump")}
        description={t("form.pump_text")}
        paths={[["device_profile_id"], ["rounding_policy_key"], ["max_rounding_deviation_pct"]]}
        hint="no_rounding"
      >
        <ChoiceRow
          ctx={ctx}
          path={["device_profile_id"]}
          options={devices.map((d) => ({ value: d.id, label: d.name }))}
        />
        <ChoiceRow
          ctx={ctx}
          path={["rounding_policy_key"]}
          options={(singleDose ? [...ROUNDING, "choose_step"] : ROUNDING).map((v) => ({ value: v, label: t(`form.rounding.${v}`) }))}
        />
        {singleDose && <NumberRow ctx={ctx} path={["max_rounding_deviation_pct"]} />}
      </Section>

      <Section
        ctx={ctx}
        title={t("form.notes")}
        description={t("form.notes_text")}
        paths={[["notes"], ["source"], ["review_due"], ["fictitious"]]}
      >
        <ListRow
          ctx={ctx}
          path={["notes"]}
          blank=""
          empty={t("form.no_notes")}
          render={(i) => <TextRow ctx={ctx} path={["notes", i]} stacked label={`${i + 1}.`} />}
        />
        <TextRow ctx={ctx} path={["source"]} long />
        <DateRow ctx={ctx} path={["review_due"]} hint="review_due" />
        <SwitchRow ctx={ctx} path={["fictitious"]} />
        {others.map((key) => (
          <TextRow key={key} ctx={ctx} path={[key]} />
        ))}
      </Section>
    </div>
  );
}

function Section({
  ctx,
  title,
  description,
  paths,
  hint,
  action,
  children,
}: {
  ctx: Ctx;
  title: string;
  description: string;
  paths: Path[];
  hint?: HintTopic;
  action?: ReactNode;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const changed = paths.some((p) => ctx.changed(p));
  return (
    <Card className={cn("gap-4", changed && "border-warning/60")}>
      <CardHeader>
        <CardTitle className="flex items-center gap-1.5 text-base">
          {title}
          {hint && <Hint topic={hint} />}
          {changed && <Badge variant="warning">{t("form.changed")}</Badge>}
        </CardTitle>
        <CardDescription>{description}</CardDescription>
        {action && <CardAction>{action}</CardAction>}
      </CardHeader>
      <CardContent className="flex flex-col gap-1">{children}</CardContent>
    </Card>
  );
}
