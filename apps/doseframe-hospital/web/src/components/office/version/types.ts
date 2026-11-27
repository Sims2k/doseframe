import type { Evaluation } from "@/components/office/protocol-form";
import { api, type ProtocolTitle } from "@/lib/api";
import type { Json } from "@/lib/json-path";

/** One protocol version as the office sees it, with what the signed-in person may do. */
export type Detail = {
  id: string;
  protocol: { id: string; name: string };
  title: ProtocolTitle;
  medication: { id: string; name: string };
  number: number;
  state: string;
  author: string;
  reviewer: string | null;
  based_on: string | null;
  change_reason: string;
  effective_from: string | null;
  review_overdue: boolean;
  /** The hospital's date on the server, the earliest start date an approval accepts. */
  today: string;
  content: Json;
  events: { kind: string; at: string; actor: string | null; reason: string | null; fallback_note: string | null }[];
  evaluation: Evaluation;
  may: { edit: boolean; submit: boolean; review: boolean; withdraw: boolean; derive: boolean };
  approval_reasons: { not_author: boolean; approver_role: boolean; complete: boolean; cases_pass: boolean };
};
export type Change = { path: string; before: string | null; after: string | null };
export type Loaded = { detail: Detail; diff: Change[]; base: Detail | null };

/** The version, its changes, and the version it is based on (for marking changed fields). */
export async function fetchVersion(id: string): Promise<Loaded> {
  const [detail, diff] = await Promise.all([api<Detail>(`/versions/${id}`), api<Change[]>(`/versions/${id}/diff`)]);
  const base = detail.based_on ? await api<Detail>(`/versions/${detail.based_on}`) : null;
  return { detail, diff, base };
}
