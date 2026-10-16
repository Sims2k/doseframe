"use client";

import { useEffect, useState } from "react";
import { errorCode, post } from "@/lib/api";
import { current, empty, fail, type LiveState, previous, receive, start } from "@/lib/live-state";

/** Recalculates after the inputs settle; current/previous are derived from the inputs rendered now. */
export function useLiveResult<B extends object, R>(path: string, body: B | null, delay = 300) {
  const key = body === null ? null : JSON.stringify(body);
  const [state, setState] = useState<LiveState<R>>(empty<R>());

  useEffect(() => {
    if (key === null) return;
    const id = crypto.randomUUID();
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setState((s) => start(s, id, key));
      post<unknown>(path, { ...JSON.parse(key), request_id: id }, controller.signal)
        .then((reply) => {
          if (!controller.signal.aborted) setState((s) => receive(s, reply));
        })
        .catch((e) => {
          if (!controller.signal.aborted) setState((s) => fail(s, id, errorCode(e)));
        });
    }, delay);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [path, key, delay]);

  const now = current(state, key);
  return {
    current: now,
    previous: previous(state, key),
    pending: key !== null && now === null && state.error === null,
    error: key === null ? null : state.error,
  };
}
