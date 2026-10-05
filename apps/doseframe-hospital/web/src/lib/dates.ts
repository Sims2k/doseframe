import type { Locale } from "@/lib/numbers";

/**
 * Dates from the backend arrive as ISO strings. A plain date ("2026-10-05") is read as a local
 * day, not as midnight UTC, so it never shifts to the day before. Text that is not a date is
 * shown as it is.
 */
function parse(value: string): Date | null {
  const date = new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value);
  return Number.isNaN(date.getTime()) ? null : date;
}

/** A day in the language's long form, e.g. "5. Oktober 2026". */
export function formatDate(value: string, locale: Locale): string {
  const date = parse(value);
  return date ? date.toLocaleDateString(locale, { dateStyle: "long" }) : value;
}

/** A moment with date and time, e.g. "05.10.2026, 14:30". */
export function formatDateTime(value: string, locale: Locale): string {
  const date = parse(value);
  return date ? date.toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" }) : value;
}
