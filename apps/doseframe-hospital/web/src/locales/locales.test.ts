import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { HINTS } from "../lib/hints";
import de from "./de.json";
import en from "./en.json";
import ptBR from "./pt-BR.json";

/** Translation check (spec Section 12): both languages have every key the interface uses. */
function keys(obj: object, prefix = ""): string[] {
  return Object.entries(obj).flatMap(([k, v]) =>
    typeof v === "object" && v !== null ? keys(v, `${prefix}${k}.`) : [`${prefix}${k}`],
  );
}

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sources(path);
    return /\.tsx?$/.test(name) && !name.endsWith(".test.ts") ? [path] : [];
  });
}

describe("translations", () => {
  it("the three languages have the same keys", () => {
    expect(keys(de).sort()).toEqual(keys(en).sort());
    expect(keys(ptBR).sort()).toEqual(keys(en).sort());
  });

  it("every literal key used in the code exists", () => {
    const all = new Set(keys(en));
    const used = sources(join(__dirname, "..")).flatMap((file) =>
      [...readFileSync(file, "utf8").matchAll(/\bt\(\s*"([a-z_]+(?:\.[a-z_]+)+|[a-z_]+)"/g)].map((m) => m[1]),
    );
    const missing = [...new Set(used)].filter((key) => !all.has(key));
    expect(missing).toEqual([]);
  });

  it("every hint topic has a title and a body", () => {
    const wanted = HINTS.flatMap((topic) => [`hints.${topic}.title`, `hints.${topic}.body`]);
    for (const [language, locale] of [["en", en], ["de", de], ["pt-BR", ptBR]] as const) {
      const all = new Set(keys(locale));
      expect({ language, missing: wanted.filter((k) => !all.has(k)) }).toEqual({ language, missing: [] });
    }
  });
});
