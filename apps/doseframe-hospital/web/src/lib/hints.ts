/** Every hint has a title and a body under `hints.<topic>` in the locale files. */
export const HINTS = [
  "weight",
  "version",
  "dose_unit",
  "stock",
  "pump_rate",
  "final_concentration",
  "setting",
  "deviation",
  "unit_block",
  "limits",
  "no_rounding",
  "cross_check",
  "running_rate",
  "lifecycle",
  "four_eyes",
  "effective_from",
  "review_due",
  "derive",
  "reference_cases",
  "withdraw",
] as const;
export type HintTopic = (typeof HINTS)[number];
