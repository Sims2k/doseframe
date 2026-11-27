/**
 * The API client. Every call goes to /api on the same origin (Next rewrites it to the backend),
 * so the session cookie stays strict. Case values travel in POST bodies only, never in URLs,
 * and responses are not cached.
 */

export type Quantity = { value: string; unit: string };
export type Severity = "info" | "warn" | "block";
export type Finding = {
  code: string;
  severity: Severity;
  message: string;
  params: Record<string, string>;
};
export type Step = { key: string; operation: string; operands: Quantity[]; result: Quantity };
export type Derivation = { value: Quantity; steps: Step[] };
export type Stock = { label: string; strength: Quantity };

/** The standard protocol name in parts (V3-12); `text` is the German canonical form. */
export type ProtocolTitle = {
  text: string;
  drug: string;
  strength: Quantity | null;
  carrier: string | null;
  syringe: Quantity | null;
  weight: { lower: Quantity | null; upper: Quantity | null };
  addition: string;
};

export type VersionRef = {
  version_id: string;
  protocol_id: string;
  protocol_name: string;
  title: ProtocolTitle | null;
  number: number;
  medication_name: string;
  scheme_kind: string;
  dose_unit: string;
  weight_scope: { lower: Quantity | null; upper: Quantity | null };
  stock_solutions: Stock[];
  notes: string[];
  fictitious: boolean;
  review_overdue: boolean;
  /** The pump profile the protocol names; carries any unconfirmed-limit note (V2-08). */
  device_name: string | null;
};

export type PreparationStep = {
  kind: "draw" | "fill_up" | "dilute";
  substance: string;
  volume: Quantity;
  amount: Quantity | null;
  total_volume: Quantity | null;
  concentration: Quantity | null;
};

export type Preparation = {
  stock: Stock;
  drug_amount: Quantity;
  final_volume: Quantity;
  final_concentration: Quantity;
  drawn_volume: Quantity;
  intermediate_concentration: Quantity | null;
  shelf_life_note: string | null;
  steps: PreparationStep[];
};

export type Trace = { version_id: string; version_number: number };
export type UsualRange = { lower: Quantity; upper: Quantity };
export type UnitOptions = { default: string; usual: string[]; more: string[] };

export type Match = {
  requires_label_concentration?: boolean;
  version: VersionRef;
  workflow: "infusion" | "single_dose";
  units: { dose: UnitOptions; weight: string[] };
  concentration: Quantity | null;
  reference_dose: Quantity | null;
};

export type Unavailable = {
  status: "unavailable";
  request_id: string;
  reason: string;
  fallback_note: string;
  since: string | null;
};
export type Blocked = {
  status: "blocked";
  request_id: string;
  trace: Trace;
  version: VersionRef;
  findings: Finding[];
};

export type SettingStep = {
  setting: Quantity;
  delivered_dose: Quantity | null;
  deviation_pct: string | null;
  findings: Finding[];
};

export type CalculationOk = {
  status: "ok";
  request_id: string;
  trace: Trace;
  version: VersionRef;
  dose_entered: Quantity;
  weight: Quantity;
  weight_kg: Quantity;
  usual_range: UsualRange | null;
  dose_views: Quantity[];
  dose: Quantity;
  stock: Stock | null;
  preparation: Preparation | null;
  concentration: Derivation | null;
  exact_rate: Derivation;
  suggested_setting: Quantity | null;
  setting_steps: SettingStep[];
  suggested_dose: Quantity | null;
  suggested_deviation_pct: string | null;
  setting: Quantity | null;
  dose_at_setting: Derivation | null;
  deviation_pct: string | null;
  findings: Finding[];
};
export type CalculationResponse = CalculationOk | Blocked | Unavailable;

export type DoseOption = {
  amount: Quantity | null;
  volume: Quantity;
  deviation_pct: string | null;
  delivered_daily_dose: Quantity | null;
  preparation: {
    stock: Stock;
    amount: Quantity;
    volume: Quantity;
    steps: { kind: string; substance: string; volume: Quantity }[];
    diluent?: string | null;
  } | null;
  findings: Finding[];
};

export type SingleDoseOk = {
  status: "ok";
  request_id: string;
  version: VersionRef;
  trace: Trace;
  weight: Quantity;
  weight_kg: Quantity;
  daily_dose_entered: Quantity;
  daily_dose: Quantity;
  stock: Stock;
  exact: Derivation;
  exact_volume: Quantity;
  options: DoseOption[];
  offers_choice: boolean;
  doses_per_day: number;
  usual_range: UsualRange | null;
  findings: Finding[];
};
export type SingleDoseResponse = SingleDoseOk | (Blocked & { option_findings?: Finding[][]; fallback_note?: string | null }) | Unavailable;

export type ReverseCheckOk = {
  status: "ok";
  request_id: string;
  trace: Trace;
  version: VersionRef;
  weight: Quantity;
  weight_kg: Quantity;
  dose_views: Quantity[];
  usual_range: UsualRange | null;
  infused: { volume: Quantity; drug_amount: Quantity; estimate: true } | null;
  rate: Quantity;
  rate_difference: Quantity | null;
  concentration: Quantity | null;
  concentration_source: "label" | "protocol";
  protocol_concentration: Quantity | null;
  implied_preparation_weight: Quantity | null;
  delivered_dose: Derivation;
  prescribed_dose: Quantity | null;
  deviation_pct: string | null;
  findings: Finding[];
};
export type ReverseCheckResponse = ReverseCheckOk | Blocked | Unavailable;

export type ApiErrorBody = {
  error: { code: string; message: string; findings?: Finding[]; fields?: string[] };
};

export class ApiError extends Error {
  constructor(
    public status: number,
    public body: ApiErrorBody | null,
  ) {
    super(body?.error.message ?? `HTTP ${status}`);
  }
  get code(): string {
    return this.body?.error.code ?? (this.status === 0 ? "network" : "http_error");
  }
}

/**
 * The error code of a failed call, for `errors.<code>` in the translations. The backend's message
 * text is English and meant for logs; the interface never shows it.
 */
export function errorCode(e: unknown): string {
  return e instanceof ApiError ? e.code : "network";
}

/** Fired when the server ends an idle session, so the screen can say so instead of failing. */
export const SESSION_ENDED = "doseframe:session-ended";
/** Fired when a bedside request needs the ward access code, so the ward gate can ask for it. */
export const WARD_LOCKED = "doseframe:ward-locked";

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...init,
      cache: "no-store",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", ...(init.headers ?? {}) },
    });
  } catch {
    if (init.signal?.aborted) throw new DOMException("aborted", "AbortError");
    throw new ApiError(0, null);
  }
  const body = await response.json().catch(() => null);
  if (init.signal?.aborted) throw new DOMException("aborted", "AbortError");
  if (!response.ok) {
    const error = new ApiError(response.status, body as ApiErrorBody | null);
    if (error.code === "session_expired" && typeof window !== "undefined") {
      window.dispatchEvent(new Event(SESSION_ENDED));
    }
    if (error.code === "ward_locked" && typeof window !== "undefined") {
      window.dispatchEvent(new Event(WARD_LOCKED));
    }
    throw error;
  }
  return body as T;
}

export const post = <T>(path: string, body: unknown, signal?: AbortSignal) =>
  api<T>(path, { method: "POST", body: JSON.stringify(body), signal });
export const put = <T>(path: string, body: unknown) =>
  api<T>(path, { method: "PUT", body: JSON.stringify(body) });
export const patch = <T>(path: string, body: unknown) =>
  api<T>(path, { method: "PATCH", body: JSON.stringify(body) });
