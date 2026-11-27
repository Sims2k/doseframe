import { describe, expect, it } from "vitest";
import { formatDate, formatDateTime } from "./dates";

describe("formatDate", () => {
  it("shows a plain date as that local day", () => {
    expect(formatDate("2026-10-05", "en")).toBe("October 5, 2026");
    expect(formatDate("2026-10-05", "de")).toBe("5. Oktober 2026");
  });

  it("keeps text that is not a date", () => {
    expect(formatDate("soon", "en")).toBe("soon");
  });
});

describe("formatDateTime", () => {
  it("shows date and time, never the raw ISO text", () => {
    const text = formatDateTime("2026-10-05T12:30:00", "de");
    expect(text).toContain("05.10.2026");
    expect(text).toContain("12:30");
    expect(formatDateTime("2026-10-05T12:30:00", "en")).toContain("Oct 5, 2026");
  });
});

it("Brazilian Portuguese uses a day-first date", () => {
  expect(formatDate("2026-10-05", "pt-BR")).toBe("5 de outubro de 2026");
});
