"use client";

import { useId, useState } from "react";
import { useTranslation } from "react-i18next";
import { useLocale } from "@/components/providers";
import { Input, Label } from "@/components/ui/input";
import type { Quantity } from "@/lib/api";
import { formatDecimal, formatPercent, parseDecimal } from "@/lib/numbers";
import { cn } from "@/lib/utils";

/** A number shown with its unit, always together (UX-01). */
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
    <span className={cn("whitespace-nowrap font-mono", className)}>
      {formatDecimal(q.value, locale, digits)}&nbsp;{q.unit}
    </span>
  );
}

export function Percent({ value }: { value: string | null | undefined }) {
  const locale = useLocale();
  if (value == null) return <span className="text-muted-foreground">—</span>;
  return <span className="whitespace-nowrap font-mono">{formatPercent(value, locale)}</span>;
}

/**
 * A number input with its unit fixed next to it. The text is parsed into a decimal string;
 * nothing is pre-filled from earlier cases (UX-02).
 */
export function QuantityField({
  label,
  unit,
  onValue,
  hint,
  autoFocus,
  name,
  size = "default",
}: {
  label: string;
  unit: string;
  onValue: (value: string | null) => void;
  hint?: string;
  autoFocus?: boolean;
  name?: string;
  size?: "default" | "lg";
}) {
  const { t } = useTranslation();
  const id = useId();
  const [text, setText] = useState("");
  const parsed = text.trim() === "" ? null : parseDecimal(text);
  const error = parsed && !parsed.ok ? t(`input.${parsed.reason}`) : null;
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>{label}</Label>
      <div className="flex items-stretch rounded-xl focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2">
        <Input
          id={id}
          name={name}
          inputMode="decimal"
          autoComplete="off"
          autoFocus={autoFocus}
          value={text}
          aria-invalid={error ? true : undefined}
          aria-describedby={error || hint ? `${id}-help` : undefined}
          className={cn(
            "rounded-r-none font-mono focus-visible:ring-0 focus-visible:outline-none",
            size === "lg" && "h-20 text-4xl font-semibold tracking-tight",
          )}
          onChange={(event) => {
            const next = event.target.value;
            setText(next);
            const result = next.trim() === "" ? null : parseDecimal(next);
            onValue(result?.ok ? result.value : null);
          }}
        />
        <span
          className={cn(
            "flex min-w-20 items-center justify-center rounded-r-xl border border-l-0 border-input bg-muted px-4 font-mono text-sm",
            size === "lg" && "min-w-32 text-lg",
          )}
        >
          {unit}
        </span>
      </div>
      {(error || hint) && (
        <p id={`${id}-help`} className={cn("text-sm", error ? "text-destructive" : "text-muted-foreground")}>
          {error ?? hint}
        </p>
      )}
    </div>
  );
}
