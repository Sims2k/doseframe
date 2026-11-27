/**
 * Numbers at the edge of the app. Values travel as decimal strings and are never turned into
 * JavaScript floats: a float would add binary rounding to a dose.
 *
 * Input: the decimal comma and the decimal point are both accepted. A value that could be read
 * with a thousands separator ("1.000", "2,400") is refused, because 1000 and 1 would be a factor
 * of a thousand apart. Values below one need a leading zero ("0,096", never ",096").
 */

export type Locale = "en" | "de" | "pt-BR";

export function isLocale(value: unknown): value is Locale {
  return value === "en" || value === "de" || value === "pt-BR";
}

export type ParseResult =
  | { ok: true; value: string }
  | { ok: false; reason: "empty" | "not_a_number" | "ambiguous" | "leading_zero" | "negative" };

export function parseDecimal(input: string): ParseResult {
  const text = input.trim().replace(/\s+/g, "");
  if (text === "") return { ok: false, reason: "empty" };
  if (text.startsWith("-")) return { ok: false, reason: "negative" };
  if (/^[.,]\d/.test(text)) return { ok: false, reason: "leading_zero" };
  const match = /^(\d+)(?:([.,])(\d+))?$/.exec(text);
  if (!match) return { ok: false, reason: "not_a_number" };
  const [, whole, separator, fraction] = match;
  if (separator && isAmbiguous(whole, fraction)) return { ok: false, reason: "ambiguous" };
  const normalizedWhole = whole.replace(/^0+(?=\d)/, "");
  return { ok: true, value: fraction ? `${normalizedWhole}.${fraction}` : normalizedWhole };
}

function isAmbiguous(whole: string, fraction: string): boolean {
  // "1.000" or "2,400": a thousands separator in one language, a decimal in the other.
  return fraction.length === 3 && whole.length <= 3 && !/^0/.test(whole);
}

/** Round a decimal string to `significant` digits (half to even), as a plain decimal string. */
export function roundSignificant(value: string, significant: number): string {
  const negative = value.startsWith("-");
  const unsigned = negative ? value.slice(1) : value;
  const [whole, fraction = ""] = unsigned.split(".");
  const digits = (whole + fraction).replace(/^0+/, "");
  if (digits === "" || /^0*$/.test(whole + fraction)) return "0";
  // position of the decimal point relative to the first significant digit
  const leadingZeros = (whole + fraction).length - (whole + fraction).replace(/^0+/, "").length;
  const pointIndex = whole.length - leadingZeros;
  if (digits.length <= significant) {
    return trim(place(digits, pointIndex), negative);
  }
  let kept = digits.slice(0, significant);
  const rest = digits.slice(significant);
  const first = Number(rest[0]);
  const tail = rest.slice(1).replace(/0+$/, "");
  const lastKept = Number(kept[kept.length - 1]);
  const roundUp = first > 5 || (first === 5 && (tail !== "" || lastKept % 2 === 1));
  let point = pointIndex;
  if (roundUp) {
    const incremented = incrementDigits(kept);
    if (incremented.length > kept.length) point += 1;
    kept = incremented.slice(0, significant);
  }
  return trim(place(kept, point), negative);
}

function incrementDigits(digits: string): string {
  const chars = digits.split("").map(Number);
  for (let i = chars.length - 1; i >= 0; i--) {
    if (chars[i] < 9) {
      chars[i] += 1;
      return chars.join("");
    }
    chars[i] = 0;
  }
  return `1${chars.join("")}`;
}

function place(digits: string, point: number): string {
  if (point <= 0) return `0.${"0".repeat(-point)}${digits}`;
  if (point >= digits.length) return digits + "0".repeat(point - digits.length);
  return `${digits.slice(0, point)}.${digits.slice(point)}`;
}

function trim(text: string, negative: boolean): string {
  const trimmed = text.includes(".") ? text.replace(/0+$/, "").replace(/\.$/, "") : text;
  return negative && trimmed !== "0" ? `-${trimmed}` : trimmed;
}

/** A decimal string for display: rounded, with the language's decimal separator. */
export function formatDecimal(value: string, locale: Locale, significant = 4): string {
  const rounded = roundSignificant(value, significant);
  return locale !== "en" ? rounded.replace(".", ",") : rounded;
}

/** A deviation in percent with sign and (by default) two decimal places, e.g. "+4.17 %". */
export function formatPercent(value: string, locale: Locale, decimals = 2): string {
  const negative = value.startsWith("-");
  const [whole, fraction = ""] = (negative ? value.slice(1) : value).split(".");
  const cents = roundSignificant(`${whole}.${fraction}`, whole.replace(/^0+/, "").length + decimals);
  const [w, f = ""] = cents.split(".");
  const fixed = `${w}.${(f + "0".repeat(decimals)).slice(0, decimals)}`;
  const isZero = /^0\.0*$/.test(fixed);
  const sign = isZero ? "±" : negative ? "−" : "+";
  const text = locale !== "en" ? fixed.replace(".", ",") : fixed;
  return `${sign}${text} %`;
}

/** Whether two decimal strings are the same number ("0.10" and "0.1" are). */
export function sameDecimal(a: string, b: string): boolean {
  return roundSignificant(a, 34) === roundSignificant(b, 34);
}

/**
 * Decimal numbers inside a text from the backend (finding parameters such as "0.096 ml/h") in
 * the language's notation. A mixed decimal separator on one screen is a factor-of-ten risk.
 */
export function localizeNumbers(text: string, locale: Locale): string {
  return text.replace(/\d+\.\d+/g, (n) => formatDecimal(n, locale, 12));
}

/** A quantity as plain text, e.g. "0,096 ml/h"; a missing one is a dash. */
export function formatQuantity(
  quantity: { value: string; unit: string } | null | undefined,
  locale: Locale,
  significant = 4,
): string {
  return quantity ? `${formatDecimal(quantity.value, locale, significant)} ${quantity.unit}` : "—";
}

/** Finding parameters in the language's notation, ready for the translated finding text. */
export function localizeParams(params: Record<string, string>, locale: Locale): Record<string, string> {
  return Object.fromEntries(Object.entries(params).map(([k, v]) => [k, localizeNumbers(v, locale)]));
}
