/** Pure bookkeeping for live results: which reply belongs to which inputs (V2-20). */
export type LiveState<R> = {
  pendingId: string | null;
  pendingKey: string | null;
  last: R | null;
  lastKey: string | null;
  error: string | null;
};

export const empty = <R>(): LiveState<R> => ({ pendingId: null, pendingKey: null, last: null, lastKey: null, error: null });

export function start<R>(s: LiveState<R>, id: string, key: string): LiveState<R> {
  return { ...s, pendingId: id, pendingKey: key, error: null };
}

export function receive<R>(s: LiveState<R>, reply: unknown): LiveState<R> {
  const id = typeof reply === "object" && reply !== null ? (reply as { request_id?: unknown }).request_id : undefined;
  if (s.pendingId === null) return s; // nothing outstanding: a late reply changes nothing
  // A malformed reply cannot be matched to a request, so it fails the current result but keeps the
  // pending request: a newer reply still arrives and shows.
  if (typeof id !== "string") return { ...s, last: null, lastKey: null, error: "malformed_reply" };
  if (id !== s.pendingId) return s; // stale: an older request answered late
  return { pendingId: null, pendingKey: null, last: reply as R, lastKey: s.pendingKey, error: null };
}

export function fail<R>(s: LiveState<R>, id: string, code: string): LiveState<R> {
  if (id !== s.pendingId) return s;
  return { pendingId: null, pendingKey: null, last: null, lastKey: null, error: code };
}

export function current<R>(s: LiveState<R>, key: string | null): R | null {
  return key !== null && s.lastKey === key && s.pendingId === null && s.error === null ? s.last : null;
}

export function previous<R>(s: LiveState<R>, key: string | null): R | null {
  return s.last !== null && s.lastKey !== key ? s.last : null;
}
