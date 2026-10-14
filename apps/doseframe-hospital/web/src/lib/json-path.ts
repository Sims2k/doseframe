import type { Locale } from "@/lib/numbers";

/**
 * Protocol content is edited as plain JSON, addressed by paths such as
 * ["scheme", "stock_solutions", 0, "label"]. Updates never change the value in place.
 */
export type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
export type Obj = { [key: string]: Json };
export type Path = (string | number)[];

/** The value at `path`, or undefined when the path leads nowhere. */
export function at(value: Json | undefined, path: Path): Json | undefined {
  return path.reduce<Json | undefined>((node, key) => {
    if (node === null || node === undefined || typeof node !== "object") return undefined;
    return (node as Record<string | number, Json>)[key];
  }, value);
}

/** A copy of `value` with `next` at `path`; missing objects on the way are created. */
export function setAt(value: Json, path: Path, next: Json): Json {
  if (path.length === 0) return next;
  const [key, ...rest] = path;
  if (Array.isArray(value)) return value.map((item, i) => (i === key ? setAt(item, rest, next) : item));
  const obj = (value ?? {}) as Obj;
  return { ...obj, [key]: setAt(obj[key as string] ?? null, rest, next) };
}

export function isQuantity(value: Json | undefined): value is { value: string; unit: string } {
  return typeof value === "object" && value !== null && !Array.isArray(value) && "value" in value && "unit" in value;
}

/** Protocol values are shown exactly as approved, never rounded. */
export function exact(value: string, locale: Locale): string {
  return locale === "de" ? value.replace(".", ",") : value;
}
