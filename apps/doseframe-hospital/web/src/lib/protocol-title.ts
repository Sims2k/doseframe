import type { ProtocolTitle, Quantity } from "./api";
import { formatDecimal, type Locale } from "./numbers";

type T = (key: string, params?: Record<string, string>) => string;

const exactNumber = (q: Quantity, locale: Locale) => formatDecimal(q.value, locale, 12);
const exact = (q: Quantity, locale: Locale) => `${exactNumber(q, locale)} ${q.unit}`;

/** The weight range in words: lower included, upper excluded ("< 10 kg", "1 bis < 10 kg"). */
export function weightText(weight: ProtocolTitle["weight"], t: T, locale: Locale): string {
  const { lower, upper } = weight;
  if (!lower && !upper) return t("title.all_weights");
  if (!lower && upper) return t("title.below", { upper: exact(upper, locale) });
  if (lower && !upper) return t("title.from", { lower: exact(lower, locale) });
  const lo = lower!.unit === upper!.unit ? exactNumber(lower!, locale) : exact(lower!, locale);
  return t("title.between", { lower: lo, upper: exact(upper!, locale) });
}

/**
 * The standard name as two parts: the head (drug and strength) and the details (carrier or
 * syringe, weight range, optional addition). Shown in this order everywhere (V3-12).
 */
export function titleParts(title: ProtocolTitle, t: T, locale: Locale): { head: string; details: string[] } {
  const head = title.strength ? `${title.drug} ${exact(title.strength, locale)}` : title.drug;
  const details: string[] = [];
  if (title.carrier) details.push(title.carrier);
  if (title.syringe) details.push(t("title.syringe", { volume: exactNumber(title.syringe, locale), unit: title.syringe.unit }));
  details.push(weightText(title.weight, t, locale));
  if (title.addition) details.push(title.addition);
  return { head, details };
}

export const SEPARATOR = " · ";

/** The standard name on one line, for labels, trace lines and copied text. */
export function titleText(title: ProtocolTitle | null, fallback: string, t: T, locale: Locale): string {
  if (!title) return fallback;
  const { head, details } = titleParts(title, t, locale);
  return [head, ...details].join(SEPARATOR);
}
