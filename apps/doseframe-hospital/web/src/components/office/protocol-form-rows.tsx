"use client";

import { PlusIcon, Trash2Icon } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Hint } from "@/components/hint";
import { useLocale } from "@/components/providers";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { InputGroup, InputGroupInput } from "@/components/ui/input-group";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import { Textarea } from "@/components/ui/textarea";
import { api, type UnitOptions } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import type { HintTopic } from "@/lib/hints";
import { at, exact, isQuantity, type Json, type Path } from "@/lib/json-path";
import { cn } from "@/lib/utils";

/**
 * The rows of the protocol form: one labelled value each, shown as text in a published version
 * and as a typed control in a draft. A row that differs from the base version is marked.
 */
export type Ctx = {
  value: Json;
  base: Json | undefined;
  readOnly: boolean;
  changed: (path: Path) => boolean;
  set: (path: Path, next: Json) => void;
};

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

export function QuantityRow({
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

export function TextRow({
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

export function ChoiceRow({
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

/**
 * A number typed as text. A decimal stays a string (decimals travel as strings, P-02); an integer
 * is a JSON number. An empty field is null, so the server reports the missing value.
 */
export function NumberRow({
  ctx,
  path,
  integer,
  hint,
}: {
  ctx: Ctx;
  path: Path;
  integer?: boolean;
  hint?: HintTopic;
}) {
  const { t } = useTranslation();
  const raw = at(ctx.value, path);
  const text = raw === null || raw === undefined ? "" : String(raw);
  return (
    <Row ctx={ctx} path={path} hint={hint}>
      {ctx.readOnly ? (
        text ? <span className="font-mono tabular-nums">{text}</span> : <Empty />
      ) : (
        <Input
          aria-label={fieldLabel(t, path)}
          inputMode={integer ? "numeric" : "decimal"}
          className="w-28 bg-card font-mono tabular-nums"
          value={text}
          onChange={(e) => {
            if (integer) {
              const digits = e.target.value.replace(/\D/g, "");
              ctx.set(path, digits === "" ? null : Number(digits));
            } else {
              const decimal = e.target.value.replace(",", ".").trim();
              ctx.set(path, decimal === "" ? null : decimal);
            }
          }}
        />
      )}
    </Row>
  );
}

const NO_UNIT = "__none";
const USUAL_UNIT_SLOTS = 3;

/**
 * Up to three usual units of the dose unit's kind (V2-02). The choices come from the server and
 * follow the draft's dose unit; the dose unit itself is always offered and is not listed here.
 */
export function UsualUnitsRow({ ctx, path, doseUnit }: { ctx: Ctx; path: Path; doseUnit: string }) {
  const { t } = useTranslation();
  const raw = at(ctx.value, path);
  const chosen = Array.isArray(raw) ? raw.map(String) : [];
  const [offered, setOffered] = useState<string[]>([]);

  useEffect(() => {
    if (ctx.readOnly || !doseUnit) return;
    let active = true;
    const timer = setTimeout(() => {
      api<UnitOptions>(`/office/unit-options?dose_unit=${encodeURIComponent(doseUnit)}`)
        .then((o) => {
          if (active) setOffered([...o.usual, ...o.more]);
        })
        .catch(() => {
          if (active) setOffered([]);
        });
    }, 300);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [ctx.readOnly, doseUnit]);

  const label = fieldLabel(t, path);
  const choose = (slot: number, unit: string) => {
    const next = [...chosen];
    if (unit === NO_UNIT) next.splice(slot, 1);
    else next[slot] = unit;
    ctx.set(path, next);
  };
  return (
    <Row ctx={ctx} path={path}>
      {ctx.readOnly ? (
        chosen.length > 0 ? <span className="font-mono">{chosen.join(", ")}</span> : <Empty />
      ) : (
        <div className="flex flex-wrap gap-2">
          {Array.from({ length: Math.min(chosen.length + 1, USUAL_UNIT_SLOTS) }, (_, slot) => {
            const current = chosen[slot];
            const options = [...new Set([...(current ? [current] : []), ...offered])];
            return (
              <Select key={slot} value={current ?? undefined} onValueChange={(v) => choose(slot, v)}>
                <SelectTrigger aria-label={`${label} ${slot + 1}`} className="w-40 bg-card font-mono">
                  <SelectValue placeholder="—" />
                </SelectTrigger>
                <SelectContent>
                  {current && <SelectItem value={NO_UNIT}>{t("office.clear")}</SelectItem>}
                  {options.map((u) => (
                    <SelectItem key={u} value={u} className="font-mono">
                      {u}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            );
          })}
        </div>
      )}
    </Row>
  );
}

export function DateRow({ ctx, path, hint }: { ctx: Ctx; path: Path; hint?: HintTopic }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const raw = at(ctx.value, path);
  const text = typeof raw === "string" ? raw : "";
  return (
    <Row ctx={ctx} path={path} hint={hint}>
      {ctx.readOnly ? (
        text ? (
          <span>{formatDate(text, locale)}</span>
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

export function SwitchRow({ ctx, path }: { ctx: Ctx; path: Path }) {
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
export function ListRow({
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
