import { describe, expect, it } from "vitest";
import { formatDecimal, formatPercent, parseDecimal, roundSignificant } from "./numbers";

describe("parseDecimal", () => {
  it.each([
    ["0.096", "0.096"],
    ["0,096", "0.096"],
    ["2,4", "2.4"],
    [" 2.4 ", "2.4"],
    ["10", "10"],
    ["007", "7"],
    ["0", "0"],
    ["1,5", "1.5"],
    ["12345,6", "12345.6"],
  ])("reads %s as %s", (input, value) => {
    expect(parseDecimal(input)).toEqual({ ok: true, value });
  });

  it.each([
    ["", "empty"],
    ["abc", "not_a_number"],
    ["1.000,5", "not_a_number"],
    ["1,2,3", "not_a_number"],
    ["1e3", "not_a_number"],
    [",096", "leading_zero"],
    [".5", "leading_zero"],
    ["-1", "negative"],
    ["1.000", "ambiguous"],
    ["2,400", "ambiguous"],
  ])("refuses %s (%s)", (input, reason) => {
    expect(parseDecimal(input)).toEqual({ ok: false, reason });
  });
});

describe("roundSignificant", () => {
  it.each([
    ["0.0208333333333", 4, "0.02083"],
    ["0.096", 4, "0.096"],
    ["4.16666666667", 3, "4.17"],
    ["0.09996", 3, "0.1"],
    ["999.96", 4, "1000"],
    ["0.125", 2, "0.12"],
    ["0.135", 2, "0.14"],
    ["0.1251", 2, "0.13"],
    ["30", 4, "30"],
    ["0", 4, "0"],
    ["-0.0208333", 3, "-0.0208"],
    ["123456", 2, "120000"],
  ])("%s to %i digits is %s", (value, digits, expected) => {
    expect(roundSignificant(value, digits)).toBe(expected);
  });
});

describe("formatting", () => {
  it("uses the decimal comma in German", () => {
    expect(formatDecimal("0.096", "de")).toBe("0,096");
    expect(formatDecimal("0.096", "en")).toBe("0.096");
    expect(formatDecimal("0.0208333333333", "de")).toBe("0,02083");
  });

  it("formats deviations with a sign", () => {
    expect(formatPercent("4.16666666667", "en")).toBe("+4.17 %");
    expect(formatPercent("4.16666666667", "de")).toBe("+4,17 %");
    expect(formatPercent("-12.5", "en")).toBe("−12.50 %");
    expect(formatPercent("0", "en")).toBe("±0.00 %");
    expect(formatPercent("0.001", "en")).toBe("±0.00 %");
    expect(formatPercent("3.125", "de", 1)).toBe("+3,1 %");
    expect(formatPercent("-0.04", "en", 1)).toBe("±0.0 %");
  });
});

describe("sameDecimal", () => {
  it("compares numbers, not text", async () => {
    const { sameDecimal } = await import("./numbers");
    expect(sameDecimal("0.10", "0.1")).toBe(true);
    expect(sameDecimal("0.1", "0.09")).toBe(false);
    expect(sameDecimal("010", "10.0")).toBe(true);
  });
});

describe("localizeNumbers", () => {
  it("localizes every decimal in a text", async () => {
    const { localizeNumbers } = await import("./numbers");
    expect(localizeNumbers("rate 0.096 ml/h is below 0.1 ml/h", "de")).toBe(
      "rate 0,096 ml/h is below 0,1 ml/h",
    );
    expect(localizeNumbers("0.096 ml/h", "en")).toBe("0.096 ml/h");
    expect(localizeNumbers("[0 kg, 10 kg)", "de")).toBe("[0 kg, 10 kg)");
    expect(localizeNumbers("2026-10-05", "de")).toBe("2026-10-05");
  });
});

describe("formatQuantity", () => {
  it("formats value and unit together, and a dash for nothing", async () => {
    const { formatQuantity } = await import("./numbers");
    expect(formatQuantity({ value: "0.096", unit: "ml/h" }, "de")).toBe("0,096 ml/h");
    expect(formatQuantity({ value: "0.0208333333", unit: "µg/kg/min" }, "en", 6)).toBe("0.0208333 µg/kg/min");
    expect(formatQuantity(null, "en")).toBe("—");
  });
});

describe("localizeParams", () => {
  it("localizes every parameter", async () => {
    const { localizeParams } = await import("./numbers");
    expect(localizeParams({ rate: "0.096 ml/h", limit: "2" }, "de")).toEqual({ rate: "0,096 ml/h", limit: "2" });
  });
});

it("Brazilian Portuguese accepts both decimal separators and displays a comma", () => {
  expect(formatDecimal("0.5", "pt-BR")).toBe("0,5");
  expect(parseDecimal("0,5")).toEqual(parseDecimal("0.5"));
  expect(parseDecimal("1.000,5").ok).toBe(false);
});
