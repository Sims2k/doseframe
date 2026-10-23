"use client";

import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { Hint, type HintTopic } from "@/components/hint";
import { useLocale } from "@/components/providers";
import { UnitSelect, type UnitChoices } from "@/components/unit-select";
import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { InputGroup, InputGroupAddon, InputGroupInput, InputGroupText } from "@/components/ui/input-group";
import type { Quantity } from "@/lib/api";
import { formatDecimal, formatPercent, parseDecimal } from "@/lib/numbers";
import { cn } from "@/lib/utils";

/** A number shown with its unit, always together (UX-01). Numbers are set in a monospace face. */
export function Q({
  q,
  digits = 4,
  className,
}: {
  q: Quantity | null | undefined;
  digits?: number;
  className?: string;
}) {
  const locale = useLocale();
  if (!q) return <span className="text-muted-foreground">—</span>;
  return (
    <span className={cn("whitespace-nowrap font-mono tabular-nums", className)}>
      {formatDecimal(q.value, locale, digits)}
      {q.unit === "1" ? null : (
        <>
          {" "}
          <span className="opacity-70">{q.unit}</span>
        </>
      )}
    </span>
  );
}

export function Percent({ value, decimals }: { value: string | null | undefined; decimals?: number }) {
  const locale = useLocale();
  if (value == null) return <span className="text-muted-foreground">—</span>;
  return <span className="whitespace-nowrap font-mono tabular-nums">{formatPercent(value, locale, decimals)}</span>;
}

/**
 * A number input with its unit fixed beside it. The text is parsed into a decimal string;
 * nothing is pre-filled from earlier cases (UX-02).
 */
export function QuantityField({
  label,
  unit,
  onValue,
  onInvalid,
  hint,
  autoFocus,
  name,
  size = "default",
  help,
  hintHelp,
  initial = "",
  units,
  onUnit,
  conversion,
}: {
  label: string;
  /** A (?) next to the label that explains the concept. */
  help?: HintTopic;
  /** A (?) next to the `hint` line. */
  hintHelp?: HintTopic;
  /** The text the field starts with, e.g. when a person steps back. */
  initial?: string;
  /** The selected unit. With `units` and `onUnit` it is chosen from a menu; the typed text stays (V2-19). */
  unit: string;
  units?: UnitChoices;
  onUnit?: (unit: string) => void;
  /** The same value in the protocol unit, as the API returned it. Shown when another unit is selected. */
  conversion?: Quantity | null;
  onValue: (value: string | null) => void;
  /** Told on every edit whether the text is non-empty but not a valid number (it is then also `null` in `onValue`). */
  onInvalid?: (invalid: boolean) => void;
  hint?: string;
  autoFocus?: boolean;
  name?: string;
  size?: "default" | "lg";
}) {
  const { t } = useTranslation();
  const id = useId();
  const [text, setText] = useState(initial);
  const parsed = text.trim() === "" ? null : parseDecimal(text);
  const error = parsed && !parsed.ok ? t(`input.${parsed.reason}`) : null;
  const large = size === "lg";
  const showConversion = Boolean(units && conversion && unit !== units.default);
  return (
    <Field data-invalid={error ? true : undefined}>
      {help ? (
        <div className="flex items-center gap-1">
          <FieldLabel htmlFor={id}>{label}</FieldLabel>
          <Hint topic={help} />
        </div>
      ) : (
        <FieldLabel htmlFor={id}>{label}</FieldLabel>
      )}
      <InputGroup className={cn("bg-card", large ? "h-20 rounded-xl" : "h-11")}>
        <InputGroupInput
          id={id}
          name={name}
          inputMode="decimal"
          autoComplete="off"
          autoFocus={autoFocus}
          value={text}
          aria-invalid={error ? true : undefined}
          className={cn("font-mono tabular-nums", large ? "text-4xl font-medium md:text-4xl" : "text-base")}
          onChange={(event) => {
            const next = event.target.value;
            setText(next);
            const result = next.trim() === "" ? null : parseDecimal(next);
            onValue(result?.ok ? result.value : null);
            onInvalid?.(result !== null && !result.ok);
          }}
        />
        <InputGroupAddon align="inline-end">
          {units && onUnit ? (
            <UnitSelect unit={unit} units={units} onUnit={onUnit} className={large ? "text-lg" : undefined} />
          ) : (
            <InputGroupText className={cn("font-mono", large && "text-lg")}>{unit}</InputGroupText>
          )}
        </InputGroupAddon>
      </InputGroup>
      {showConversion ? (
        <p data-testid="conversion" className="flex items-center gap-1 text-sm text-muted-foreground">
          <span>
            = <Q q={conversion} /> ({t("units.protocol_unit")})
          </span>
          <Hint topic="unit_conversion" className="-my-1" />
        </p>
      ) : null}
      {error ? (
        <FieldError>{error}</FieldError>
      ) : hint ? (
        <FieldDescription className="flex items-center gap-1">
          <span>{hint}</span>
          {hintHelp && <Hint topic={hintHelp} className="-my-1" />}
        </FieldDescription>
      ) : null}
    </Field>
  );
}
