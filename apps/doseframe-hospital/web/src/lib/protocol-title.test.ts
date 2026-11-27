import { describe, expect, it } from "vitest";
import type { ProtocolTitle } from "./api";
import { titleParts, titleText, weightText } from "./protocol-title";

const words: Record<string, string> = {
  "title.all_weights": "alle Gewichte",
  "title.below": "< {{upper}}",
  "title.from": "≥ {{lower}}",
  "title.between": "{{lower}} bis < {{upper}}",
  "title.syringe": "{{volume}}-{{unit}}-Spritze",
};
const t = (key: string, params: Record<string, string> = {}) =>
  (words[key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, name: string) => params[name] ?? "");

const kg = (value: string) => ({ value, unit: "kg" });
const adrenaline: ProtocolTitle = {
  text: "Adrenalin 30 µg/ml · G 5 % · < 10 kg",
  drug: "Adrenalin",
  strength: { value: "30", unit: "µg/ml" },
  carrier: "G 5 %",
  syringe: null,
  weight: { lower: null, upper: kg("10") },
  addition: "",
};

describe("standard protocol name (V3-12)", () => {
  it("puts drug and strength first, then carrier and weight range", () => {
    expect(titleText(adrenaline, "fallback", t, "de")).toBe("Adrenalin 30 µg/ml · G 5 % · < 10 kg");
  });

  it("uses the language's decimal separator and never rounds the strength", () => {
    const insulin = { ...adrenaline, drug: "Insulin", strength: { value: "0.1", unit: "IU/kg/ml" } };
    expect(titleParts(insulin, t, "de").head).toBe("Insulin 0,1 IU/kg/ml");
    expect(titleParts(insulin, t, "en").head).toBe("Insulin 0.1 IU/kg/ml");
    const precise = { ...adrenaline, strength: { value: "0.123456", unit: "mg/ml" } };
    expect(titleParts(precise, t, "en").head).toBe("Adrenalin 0.123456 mg/ml");
  });

  it("names the syringe of a single dose and keeps an addition last", () => {
    const ampicillin = {
      ...adrenaline,
      drug: "Ampicillin",
      strength: { value: "100", unit: "mg/ml" },
      carrier: null,
      syringe: { value: "1", unit: "ml" },
      weight: { lower: null, upper: kg("1") },
      addition: "Frühgeborene",
    };
    expect(titleText(ampicillin, "", t, "de")).toBe("Ampicillin 100 mg/ml · 1-ml-Spritze · < 1 kg · Frühgeborene");
  });

  it("writes the half-open weight range without overlap", () => {
    expect(weightText({ lower: kg("10"), upper: null }, t, "de")).toBe("≥ 10 kg");
    expect(weightText({ lower: kg("1"), upper: kg("10") }, t, "de")).toBe("1 bis < 10 kg");
    expect(weightText({ lower: null, upper: null }, t, "de")).toBe("alle Gewichte");
  });

  it("falls back to the server's name when there are no parts", () => {
    expect(titleText(null, "Altname", t, "de")).toBe("Altname");
  });
});
