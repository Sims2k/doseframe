import { expect, it } from "vitest";
import type { Match } from "@/lib/api";
import { prescriptionFor } from "./use-step-flow";

it("preserves the entered prescription only for a compatible protocol in the same workflow", () => {
  const previous = { workflow: "infusion" as const, dose: { value: "0.5", unit: "µg/kg/min" } };
  const compatible = {
    version: { workflow: "infusion" },
    units: { dose: { default: "mg/kg/h", usual: ["µg/kg/min"], more: [] } },
  } as Match;
  expect(prescriptionFor(previous, compatible)).toEqual(previous.dose);
  expect(prescriptionFor(previous, {
    ...compatible, units: { ...compatible.units, dose: { default: "IU/kg/h", usual: [], more: [] } },
  })).toBeNull();
  expect(prescriptionFor(previous, { ...compatible, version: { ...compatible.version, workflow: "single_dose" } })).toBeNull();
});
