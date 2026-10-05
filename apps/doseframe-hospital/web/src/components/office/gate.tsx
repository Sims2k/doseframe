"use client";

import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, api, post } from "@/lib/api";

export type Account = {
  id: string;
  username: string;
  display_name: string;
  roles: string[];
  active: boolean;
};

type OfficeState = { account: Account; logout: () => Promise<void> };
const OfficeContext = createContext<OfficeState | null>(null);

export function useAccount(): OfficeState {
  const value = useContext(OfficeContext);
  if (!value) throw new Error("useAccount outside OfficeGate");
  return value;
}

/** The protocol office needs a personal login, because the four-eyes rule needs names. */
export function OfficeGate({ children }: { children: ReactNode }) {
  const [account, setAccount] = useState<Account | null | undefined>(undefined);
  const load = useCallback(() => {
    api<Account>("/auth/me")
      .then(setAccount)
      .catch(() => setAccount(null));
  }, []);
  useEffect(load, [load]);
  const logout = async () => {
    await post("/auth/logout", {});
    setAccount(null);
  };
  if (account === undefined) return null;
  if (account === null) return <LoginForm onLogin={setAccount} />;
  return <OfficeContext.Provider value={{ account, logout }}>{children}</OfficeContext.Provider>;
}

function LoginForm({ onLogin }: { onLogin: (account: Account) => void }) {
  const { t } = useTranslation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    try {
      onLogin(await post<Account>("/auth/login", { username, password }));
    } catch (e) {
      setError(e instanceof ApiError ? e.code : "network");
    }
  };
  return (
    <Card className="mx-auto max-w-md">
      <CardHeader>
        <CardTitle>{t("office.login_title")}</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="flex flex-col gap-4">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="username">{t("office.username")}</Label>
            <Input id="username" autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)} />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="password">{t("office.password")}</Label>
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          {error && <Alert variant="destructive">{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</Alert>}
          <Button type="submit">{t("office.login")}</Button>
        </form>
      </CardContent>
    </Card>
  );
}
