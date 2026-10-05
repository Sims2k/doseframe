"use client";

import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, post, SESSION_ENDED } from "@/lib/api";

export { initials } from "@/lib/initials";

export type Account = {
  id: string;
  username: string;
  display_name: string;
  roles: string[];
  active: boolean;
};

/** Editors and approvers work on protocols; an administrator alone only manages accounts. */
export const canWorkOnProtocols = (account: Account) =>
  account.roles.some((r) => r === "editor" || r === "approver");

export const isAdmin = (account: Account) => account.roles.includes("admin");

/** undefined while the server is asked, null when nobody is signed in. */
type SessionState = {
  account: Account | null | undefined;
  /** True after the server ended the session for inactivity. */
  expired: boolean;
  signIn: (username: string, password: string) => Promise<Account>;
  signOut: () => Promise<void>;
};

const SessionContext = createContext<SessionState | null>(null);

export function useSession(): SessionState {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession outside SessionProvider");
  return value;
}

const USERNAME_KEY = "doseframe.username"; // a convenience on this device; never the password

export function rememberedUsername(): string {
  try {
    return window.localStorage.getItem(USERNAME_KEY) ?? "";
  } catch {
    return "";
  }
}

export function rememberUsername(username: string | null): void {
  try {
    if (username) window.localStorage.setItem(USERNAME_KEY, username);
    else window.localStorage.removeItem(USERNAME_KEY);
  } catch {
    // storage may be unavailable; the field then starts empty
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [account, setAccount] = useState<Account | null | undefined>(undefined);
  const [expired, setExpired] = useState(false);

  useEffect(() => {
    api<Account>("/auth/me")
      .then(setAccount)
      .catch(() => setAccount(null));
    const ended = () => {
      setAccount(null);
      setExpired(true);
    };
    window.addEventListener(SESSION_ENDED, ended);
    return () => window.removeEventListener(SESSION_ENDED, ended);
  }, []);

  const signIn = useCallback(async (username: string, password: string) => {
    const signedIn = await post<Account>("/auth/login", { username, password });
    setAccount(signedIn);
    setExpired(false);
    return signedIn;
  }, []);

  const signOut = useCallback(async () => {
    try {
      await post("/auth/logout", {});
    } finally {
      setAccount(null);
      setExpired(false);
    }
  }, []);

  const value = useMemo(() => ({ account, expired, signIn, signOut }), [account, expired, signIn, signOut]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}
