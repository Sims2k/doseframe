"use client";

import { CheckCircle2Icon, PlusIcon, Trash2Icon, XCircleIcon } from "lucide-react";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Hint } from "@/components/hint";
import { useLocale } from "@/components/providers";
import { Findings } from "@/components/results";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { InputGroup, InputGroupInput } from "@/components/ui/input-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import type { Finding, Quantity } from "@/lib/api";
import type { HintTopic } from "@/lib/hints";
import type { Locale } from "@/lib/numbers";
import { cn } from "@/lib/utils";

/**
 * Protocol content, shown and edited in sections that match how a protocol is read: who it is
 * for, how the syringe is prepared, the limits, the reference cases, the pump, the notes. A
 * published version reads as values; a draft shows inputs. Fields that differ from the version
 * a draft is based on are marked, so a review looks only at real changes.
 */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
type Obj = { [key: string]: Json };
type Path = (string | number)[];

export type CaseResult = {
  direction: string;
  computed: Quantity | null;
  passed: boolean;
  error: string | null;
};
export type Evaluation = { submittable: boolean; findings: Finding[]; cases: CaseResult[] };
export type DeviceProfile = { id: string; name: string };

const OPTIONAL_QUANTITIES = new Set(["lower", "upper", "reference_rate", "step_size", "low_rate_warning_below"]);
const DIRECTIONS = ["dose_to_rate", "rate_to_dose"] as const;
const TARGETS = ["dose", "rate", "withdrawal_volume", "setting"] as const;
const SEVERITIES = [2, 3] as const;
const ROUNDING = ["none", "nearest_pump_step"] as const;
const SECTION_KEYS = new Set([
  "weight_scope",
  "dose_unit",
  "scheme",
  "limits",
  "reference_cases",
  "rounding_policy_key",
  "device_profile_id",
  "notes",
  "source",
  "review_due",
  "fictitious",
]);

function at(value: Json | undefined, path: Path): Json | undefined {
  return path.reduce<Json | undefined>((node, key) => {
    if (node === null || node === undefined || typeof node !== "object") return undefined;
    return (node as Record<string | number, Json>)[key];
  }, value);
}

function put(value: Json, path: Path, next: Json): Json {
  if (path.length === 0) return next;
  const [key, ...rest] = path;
  if (Array.isArray(value)) return value.map((item, i) => (i === key ? put(item, rest, next) : item));
  const obj = (value ?? {}) as Obj;
  return { ...obj, [key]: put(obj[key as string] ?? null, rest, next) };
}

function isQuantity(value: Json | undefined): value is { value: string; unit: string } {
  return typeof value === "object" && value !== null && !Array.isArray(value) && "value" in value && "unit" in value;
}

/** Protocol values are shown exactly as approved, never rounded. */
function exact(value: string, locale: Locale): string {
  return locale === "de" ? value.replace(".", ",") : value;
}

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
    set: (path, next) => onChange(put(value, path, next)),
  };
  const scheme = (at(value, ["scheme"]) ?? {}) as Obj;
  const schemeKeys = Object.keys(scheme).filter((k) => k !== "kind" && k !== "stock_solutions");
  const others = value && typeof value === "object" && !Array.isArray(value)
    ? Object.keys(value).filter((k) => !SECTION_KEYS.has(k))
    : [];

  return (
    <div className="flex flex-col gap-4">
      <Section ctx={ctx} title={t("form.scope")} description={t("form.scope_text")} paths={[["weight_scope"], ["dose_unit"]]} hint="weight">
        <QuantityRow ctx={ctx} path={["weight_scope", "lower"]} optional />
        <QuantityRow ctx={ctx} path={["weight_scope", "upper"]} optional />
        <TextRow ctx={ctx} path={["dose_unit"]} mono hint="dose_unit" />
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
        paths={[["device_profile_id"], ["rounding_policy_key"]]}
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
          options={ROUNDING.map((v) => ({ value: v, label: t(`form.rounding.${v}`) }))}
        />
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

type Ctx = {
  value: Json;
  base: Json | undefined;
  readOnly: boolean;
  changed: (path: Path) => boolean;
  set: (path: Path, next: Json) => void;
};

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

function fieldLabel(t: (key: string, options?: Record<string, string>) => string, path: Path): string {
  const key = [...path].reverse().find((p) => typeof p === "string") as string;
  return t(`form.label.${key}`, { defaultValue: t(`fields.${key}`, { defaultValue: key.replaceAll("_", " ") }) });
}

/** One labelled value. In a list item the label sits above the value ("stacked"). */
function Row({
  ctx,
  path,
  label,
  hint,
  stacked,
  className,
  children,
}: {
  ctx: Ctx;
  path: Path;
  label?: string;
  hint?: HintTopic;
  stacked?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const { t } = useTranslation();
  const changed = ctx.changed(path);
  return (
    <div
      className={cn(
        "relative grid gap-1.5 rounded-md py-1.5",
        stacked ? "" : "sm:grid-cols-[13rem_1fr] sm:items-center sm:gap-4",
        changed && "bg-warning-soft/60 px-2 ring-1 ring-warning/40",
        className,
      )}
    >
      <div className="flex items-center gap-1 text-sm text-muted-foreground">
        {label ?? fieldLabel(t, path)}
        {hint && <Hint topic={hint} className="-my-1" />}
        {changed && <span className="sr-only">({t("form.changed")})</span>}
      </div>
      <div className="flex min-w-0 items-center gap-2">{children}</div>
    </div>
  );
}

function Empty() {
  return <span className="text-muted-foreground">—</span>;
}

function QuantityRow({
  ctx,
  path,
  optional,
  stacked,
}: {
  ctx: Ctx;
  path: Path;
  optional?: boolean;
  stacked?: boolean;
}) {
  const { t } = useTranslation();
  const locale = useLocale();
  const q = at(ctx.value, path);
  const label = fieldLabel(t, path);
  if (ctx.readOnly) {
    return (
      <Row ctx={ctx} path={path} stacked={stacked}>
        {isQuantity(q) ? (
          <span className="font-mono tabular-nums">
            {exact(q.value, locale)} <span className="text-muted-foreground">{q.unit}</span>
          </span>
        ) : (
          <Empty />
        )}
      </Row>
    );
  }
  if (!isQuantity(q)) {
    return (
      <Row ctx={ctx} path={path} stacked={stacked}>
        <Empty />
        <Button size="sm" variant="ghost" onClick={() => ctx.set(path, { value: "", unit: "" })}>
          <PlusIcon /> {t("office.set")}
        </Button>
      </Row>
    );
  }
  return (
    <Row ctx={ctx} path={path} stacked={stacked}>
      <InputGroup className="w-full max-w-72 bg-card">
        <InputGroupInput
          aria-label={`${label}: ${t("fields.value")}`}
          inputMode="decimal"
          className="font-mono tabular-nums"
          value={q.value}
          onChange={(e) => ctx.set(path, { ...q, value: e.target.value.replace(",", ".") })}
        />
        <span aria-hidden className="h-5 w-px bg-border" />
        <InputGroupInput
          aria-label={`${label}: ${t("fields.unit")}`}
          className="w-28 flex-none font-mono text-muted-foreground"
          value={q.unit}
          onChange={(e) => ctx.set(path, { ...q, unit: e.target.value })}
        />
      </InputGroup>
      {optional && (
        <Button size="icon" variant="ghost" aria-label={`${label}: ${t("office.clear")}`} onClick={() => ctx.set(path, null)}>
          <Trash2Icon />
        </Button>
      )}
    </Row>
  );
}

function TextRow({
  ctx,
  path,
  mono,
  long,
  optional,
  stacked,
  hint,
  label,
  className,
}: {
  ctx: Ctx;
  path: Path;
  mono?: boolean;
  long?: boolean;
  optional?: boolean;
  stacked?: boolean;
  hint?: HintTopic;
  label?: string;
  className?: string;
}) {
  const { t } = useTranslation();
  const raw = at(ctx.value, path);
  const text = raw === null || raw === undefined ? null : String(raw);
  const name = label ?? fieldLabel(t, path);
  let content: ReactNode;
  if (ctx.readOnly) {
    content = text ? <span className={cn("break-words", mono && "font-mono")}>{text}</span> : <Empty />;
  } else if (text === null) {
    content = (
      <>
        <Empty />
        <Button size="sm" variant="ghost" onClick={() => ctx.set(path, "")}>
          <PlusIcon /> {t("office.set")}
        </Button>
      </>
    );
  } else {
    const Control = long || text.length > 70 ? Textarea : Input;
    content = (
      <>
        <Control
          aria-label={name}
          className={cn("bg-card", mono && "max-w-40 font-mono")}
          value={text}
          onChange={(e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => ctx.set(path, e.target.value)}
        />
        {optional && (
          <Button size="icon" variant="ghost" aria-label={`${name}: ${t("office.clear")}`} onClick={() => ctx.set(path, null)}>
            <Trash2Icon />
          </Button>
        )}
      </>
    );
  }
  return (
    <Row ctx={ctx} path={path} stacked={stacked} hint={hint} label={label} className={className}>
      {content}
    </Row>
  );
}

function ChoiceRow({
  ctx,
  path,
  options,
  stacked,
  badge,
}: {
  ctx: Ctx;
  path: Path;
  options: { value: string | number; label: string }[];
  stacked?: boolean;
  badge?: boolean;
}) {
  const { t } = useTranslation();
  const current = at(ctx.value, path);
  const chosen = options.find((o) => String(o.value) === String(current));
  const shown = chosen?.label ?? (current === null || current === undefined ? "—" : String(current));
  return (
    <Row ctx={ctx} path={path} stacked={stacked}>
      {ctx.readOnly ? (
        badge ? (
          <Badge variant={String(current) === "3" ? "destructive" : "warning"}>{shown}</Badge>
        ) : (
          <span>{shown}</span>
        )
      ) : (
        <Select
          value={current === null || current === undefined ? undefined : String(current)}
          onValueChange={(v) => {
            const option = options.find((o) => String(o.value) === v);
            if (option) ctx.set(path, option.value);
          }}
        >
          <SelectTrigger aria-label={fieldLabel(t, path)} className="w-full max-w-80 bg-card">
            <SelectValue placeholder="—" />
          </SelectTrigger>
          <SelectContent>
            {options.map((o) => (
              <SelectItem key={String(o.value)} value={String(o.value)}>
                {o.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      )}
    </Row>
  );
}

function DateRow({ ctx, path, hint }: { ctx: Ctx; path: Path; hint?: HintTopic }) {
  const { t, i18n } = useTranslation();
  const raw = at(ctx.value, path);
  const text = typeof raw === "string" ? raw : "";
  return (
    <Row ctx={ctx} path={path} hint={hint}>
      {ctx.readOnly ? (
        text ? (
          <span>{new Date(`${text}T00:00:00`).toLocaleDateString(i18n.language, { dateStyle: "long" })}</span>
        ) : (
          <Empty />
        )
      ) : (
        <Input
          type="date"
          aria-label={fieldLabel(t, path)}
          className="w-44 bg-card"
          value={text}
          onChange={(e) => ctx.set(path, e.target.value)}
        />
      )}
    </Row>
  );
}

function SwitchRow({ ctx, path }: { ctx: Ctx; path: Path }) {
  const { t } = useTranslation();
  const on = at(ctx.value, path) === true;
  return (
    <Row ctx={ctx} path={path}>
      {ctx.readOnly ? (
        <span>{on ? t("form.yes") : t("form.no")}</span>
      ) : (
        <Switch aria-label={fieldLabel(t, path)} checked={on} onCheckedChange={(next) => ctx.set(path, next)} />
      )}
    </Row>
  );
}

/** A list of items with add and remove. `bare` lists render each item as its own bordered block. */
function ListRow({
  ctx,
  path,
  blank,
  render,
  hint,
  empty,
  bare,
}: {
  ctx: Ctx;
  path: Path;
  blank: Json;
  render: (index: number) => ReactNode;
  hint?: HintTopic;
  empty?: string;
  bare?: boolean;
}) {
  const { t } = useTranslation();
  const raw = at(ctx.value, path);
  const items = Array.isArray(raw) ? raw : [];
  const body = (
    <div className="flex flex-col gap-3">
      {items.length === 0 && empty && <p className="text-sm text-muted-foreground">{empty}</p>}
      {items.map((_, i) => (
        <div
          key={i}
          className={cn(
            "relative flex items-start gap-2 rounded-lg border p-3",
            ctx.changed([...path, i]) && "border-warning/60",
          )}
        >
          <div className="min-w-0 flex-1">{render(i)}</div>
          {!ctx.readOnly && (
            <Button
              size="icon"
              variant="ghost"
              aria-label={t("office.remove")}
              onClick={() => ctx.set(path, items.filter((__, j) => j !== i))}
            >
              <Trash2Icon />
            </Button>
          )}
        </div>
      ))}
      {!ctx.readOnly && (
        <Button
          size="sm"
          variant="outline"
          className="self-start"
          onClick={() => ctx.set(path, [...items, structuredClone(items.at(-1) ?? blank)])}
        >
          <PlusIcon /> {t("office.add")}
        </Button>
      )}
    </div>
  );
  if (bare) return body;
  return (
    <div className="flex flex-col gap-2 py-1.5">
      <div className="flex items-center gap-1 text-sm text-muted-foreground">
        {fieldLabel(t, path)}
        {hint && <Hint topic={hint} className="-my-1" />}
      </div>
      {body}
    </div>
  );
}

function CasesSummary({ evaluation }: { evaluation: Evaluation }) {
  const { t } = useTranslation();
  const passed = evaluation.cases.filter((c) => c.passed).length;
  const all = evaluation.cases.length;
  return (
    <Badge variant={all > 0 && passed === all ? "success" : "destructive"}>
      {t("form.cases_passed", { passed: String(passed), all: String(all) })}
    </Badge>
  );
}

function CaseEditor({ ctx, index, result }: { ctx: Ctx; index: number; result: CaseResult | undefined }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const path = ["reference_cases", index];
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
