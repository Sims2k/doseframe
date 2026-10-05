"use client";

import { useCallback, useState } from "react";
import { toast } from "sonner";
import { ApiError, errorCode, type Finding } from "@/lib/api";

/** Runs one office action; true when it went through. `done` is the translated confirmation. */
export type Act = (action: () => Promise<unknown>, done: string) => Promise<boolean>;

/** A failed action: the error code, and the findings when a guard refused it. */
export type ActionError = { code: string; findings?: Finding[] };

/** Run an action, reload what it changed, and confirm with a toast; a failure is kept to show. */
export function useAction(reload: () => unknown) {
  const [error, setError] = useState<ActionError | null>(null);
  const act: Act = useCallback(
    async (action, done) => {
      setError(null);
      try {
        await action();
        await reload();
        toast.success(done);
        return true;
      } catch (e) {
        setError({ code: errorCode(e), findings: e instanceof ApiError ? e.body?.error.findings : undefined });
        return false;
      }
    },
    [reload],
  );
  return { act, error, setError };
}
