"use client";

import { Minus, Plus } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

/**
 * Edits protocol content in the shape the backend stores it, field by field. Fields that differ
 * from the version this draft is based on are highlighted, so only real changes are reviewed.
 */
type Json = null | boolean | number | string | Json[] | { [key: string]: Json };

const OPTIONAL_QUANTITIES = new Set([
  "lower",
  "upper",
  "reference_rate",
  "step_size",
  "low_rate_warning_below",
]);

export function ContentEditor({
  value,
  base,
  onChange,
  readOnly = false,
}: {
  value: Json;
  base: Json | undefined;
  onChange: (next: Json) => void;
  readOnly?: boolean;
}) {
  return <Node path={[]} value={value} base={base} onChange={onChange} readOnly={readOnly} />;
}

function isQuantity(value: Json): value is { value: string; unit: string } {
  return (
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    Object.keys(value).length === 2 &&
    "value" in value &&
    "unit" in value
  );
}

function Node({
  path,
  value,
  base,
  onChange,
  readOnly,
}: {
  path: (string | number)[];
  value: Json;
  base: Json | undefined;
  onChange: (next: Json) => void;
  readOnly: boolean;
}) {
  const { t } = useTranslation();
  const changed = base !== undefined && JSON.stringify(value) !== JSON.stringify(base);
  const key = path[path.length - 1];
  const label =
    typeof key === "number"
      ? `${key + 1}.`
      : t(`fields.${key}`, { defaultValue: String(key ?? "").replaceAll("_", " ") });
  const mark = cn("rounded-md", changed && "bg-warn/15 ring-1 ring-warn/50");

  if (isQuantity(value)) {
    return (
      <Row label={label} className={mark}>
        <div className="flex gap-2">
          <Input
            aria-label={`${label} ${t("fields.value")}`}
            className="h-9 w-32 font-mono"
            value={value.value}
            readOnly={readOnly}
            onChange={(e) => onChange({ ...value, value: e.target.value.replace(",", ".") })}
          />
          <Input
            aria-label={`${label} ${t("fields.unit")}`}
            className="h-9 w-32 font-mono"
            value={value.unit}
            readOnly={readOnly}
            onChange={(e) => onChange({ ...value, unit: e.target.value })}
          />
          {!readOnly && OPTIONAL_QUANTITIES.has(String(key)) && (
            <Button size="sm" variant="ghost" onClick={() => onChange(null)} aria-label={t("office.clear")}>
              <Minus className="size-4" />
            </Button>
          )}
        </div>
      </Row>
    );
  }
  if (value === null) {
    return (
      <Row label={label} className={mark}>
        <span className="text-muted-foreground">—</span>
        {!readOnly && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => onChange(OPTIONAL_QUANTITIES.has(String(key)) ? { value: "", unit: "" } : "")}
          >
            <Plus className="size-4" /> {t("office.set")}
          </Button>
        )}
      </Row>
    );
  }
  if (typeof value === "boolean") {
    return (
      <Row label={label} className={mark}>
        <input
          type="checkbox"
          className="size-5"
          checked={value}
          disabled={readOnly}
          onChange={(e) => onChange(e.target.checked)}
        />
      </Row>
    );
  }
  if (typeof value === "string" || typeof value === "number") {
    const long = typeof value === "string" && (value.length > 60 || key === "source");
    return (
      <Row label={label} className={mark}>
        {long ? (
          <Textarea value={String(value)} readOnly={readOnly} onChange={(e) => onChange(e.target.value)} />
        ) : (
          <Input
            className="h-9"
            value={String(value)}
            readOnly={readOnly}
            onChange={(e) => onChange(typeof value === "number" ? Number(e.target.value) : e.target.value)}
          />
        )}
      </Row>
    );
  }
  if (Array.isArray(value)) {
    const baseItems = Array.isArray(base) ? base : undefined;
    return (
      <fieldset className={cn("flex flex-col gap-2 border-l-2 pl-3", mark)}>
        <legend className="text-sm font-semibold">{label}</legend>
        {value.map((item, index) => (
          <div key={index} className="flex items-start gap-2">
            <div className="flex-1">
              <Node
                path={[...path, index]}
                value={item}
                base={baseItems?.[index]}
                readOnly={readOnly}
                onChange={(next) => onChange(value.map((v, i) => (i === index ? next : v)))}
              />
            </div>
            {!readOnly && (
              <Button
                size="sm"
                variant="ghost"
                aria-label={t("office.remove")}
                onClick={() => onChange(value.filter((_, i) => i !== index))}
              >
                <Minus className="size-4" />
              </Button>
            )}
          </div>
        ))}
        {!readOnly && value.length > 0 && (
          <Button
            size="sm"
            variant="ghost"
            className="self-start"
            onClick={() => onChange([...value, structuredClone(value[value.length - 1])])}
          >
            <Plus className="size-4" /> {t("office.add")}
          </Button>
        )}
      </fieldset>
    );
  }
  const baseObject = base && typeof base === "object" && !Array.isArray(base) ? base : undefined;
  return (
    <fieldset className={cn("flex flex-col gap-2", path.length > 0 && "border-l-2 pl-3")}>
      {path.length > 0 && <legend className="text-sm font-semibold">{label}</legend>}
      {Object.entries(value).map(([k, v]) =>
        k === "kind" ? (
          <Row key={k} label={t("fields.kind")}>
            <span className="font-medium">{t(`scheme.${String(v)}`)}</span>
          </Row>
        ) : (
          <Node
            key={k}
            path={[...path, k]}
            value={v}
            base={baseObject ? baseObject[k] : undefined}
            readOnly={readOnly}
            onChange={(next) => onChange({ ...value, [k]: next })}
          />
        ),
      )}
    </fieldset>
  );
}

function Row({ label, className, children }: { label: string; className?: string; children: React.ReactNode }) {
  return (
    <div className={cn("grid items-center gap-2 px-1 py-0.5 sm:grid-cols-[14rem_1fr]", className)}>
      <span className="text-sm text-muted-foreground">{label}</span>
      <div className="flex items-center gap-2">{children}</div>
    </div>
  );
}
