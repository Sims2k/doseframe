"use client";

import { useEffect, useState } from "react";
import { errorCode, post } from "@/lib/api";
import { current, empty, fail, type LiveState, previous, receive, start } from "@/lib/live-state";

/** Recalculates after the inputs settle; current/previous are derived from the inputs rendered now. */
export function useLiveResult<B extends object, R>(path: string, body: B | null, delay = 300) {
  const key = body === null ? null : JSON.stringify(body);
  // A return to earlier values is a new input revision, including during the debounce.
  // Comparing only the serialized body would resurrect the earlier response as exportable.
  const [inputs, setInputs] = useState({ path, key, revision: 0 });
  if (inputs.path !== path || inputs.key !== key) {
    setInputs({ path, key, revision: inputs.revision + 1 });
  }
  const boundKey = key === null ? null : JSON.stringify([path, key, inputs.revision]);
  const [state, setState] = useState<LiveState<R>>(empty<R>());

  useEffect(() => {
    if (key === null || boundKey === null) return;
    const id = crypto.randomUUID();
    const controller = new AbortController();
    const timer = setTimeout(() => {
      setState((s) => start(s, id, boundKey));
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
  }, [path, key, boundKey, delay]);

  const now = current(state, boundKey);
  return {
    current: now,
    previous: previous(state, boundKey),
    pending: key !== null && now === null && state.error === null,
    error: key === null ? null : state.error,
  };
}
