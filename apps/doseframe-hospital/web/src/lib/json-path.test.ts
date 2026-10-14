import { describe, expect, it } from "vitest";
import { at, exact, isQuantity, type Json, setAt } from "./json-path";

const content: Json = {
  dose_unit: "µg/kg/min",
  scheme: { stock_solutions: [{ label: "1 mg/ml", strength: { value: "1", unit: "mg/ml" } }] },
};

describe("at", () => {
  it("follows object keys and list indexes", () => {
    expect(at(content, ["dose_unit"])).toBe("µg/kg/min");
    expect(at(content, ["scheme", "stock_solutions", 0, "label"])).toBe("1 mg/ml");
  });

  it("is undefined when the path leads nowhere", () => {
    expect(at(content, ["scheme", "missing", "deeper"])).toBeUndefined();
    expect(at(content, ["dose_unit", "x"])).toBeUndefined();
    expect(at(undefined, ["a"])).toBeUndefined();
  });
});

describe("setAt", () => {
  it("returns a changed copy and leaves the original alone", () => {
    const next = setAt(content, ["scheme", "stock_solutions", 0, "label"], "2 mg/ml");
    expect(at(next, ["scheme", "stock_solutions", 0, "label"])).toBe("2 mg/ml");
    expect(at(content, ["scheme", "stock_solutions", 0, "label"])).toBe("1 mg/ml");
    expect(at(next, ["dose_unit"])).toBe("µg/kg/min");
  });

  it("creates missing objects on the way", () => {
    expect(setAt(null, ["weight_scope", "lower"], null)).toEqual({ weight_scope: { lower: null } });
  });

  it("replaces the whole value for an empty path", () => {
    expect(setAt(content, [], 3)).toBe(3);
  });
});

describe("isQuantity", () => {
  it("recognises value and unit", () => {
    expect(isQuantity({ value: "1", unit: "kg" })).toBe(true);
    expect(isQuantity({ value: "1" })).toBe(false);
    expect(isQuantity(null)).toBe(false);
    expect(isQuantity(["value", "unit"])).toBe(false);
  });
});

describe("exact", () => {
  it("changes only the decimal separator", () => {
    expect(exact("0.0208333", "de")).toBe("0,0208333");
    expect(exact("0.0208333", "en")).toBe("0.0208333");
  });
});
