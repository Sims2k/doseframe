"use client";

import { EyeIcon, EyeOffIcon } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ErrorAlert } from "@/components/error-alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupInput } from "@/components/ui/input-group";
import { Spinner } from "@/components/ui/spinner";
import { api, errorCode, post, WARD_LOCKED } from "@/lib/api";

type WardStatus = { required: boolean; unlocked: boolean };

/**
 * With a ward access code configured on the server, the bedside pages ask for it first (spec
 * 9.5). Without one the gate is invisible. When a request later finds the ward locked again, the
 * card comes back; the page underneath stays as it was, so nothing typed is lost.
 */
export function WardGate({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const [locked, setLocked] = useState<boolean | null>(null);
  // Set once the ward has been open; a later lock hides the page but keeps what was typed.
  const [opened, setOpened] = useState(false);
  if (locked === false && !opened) setOpened(true);

  useEffect(() => {
    let active = true;
    api<WardStatus>("/auth/ward")
      .then((status) => {
        if (active) setLocked(status.required && !status.unlocked);
      })
      // Without an answer the page itself shows what went wrong with its first request.
      .catch(() => {
        if (active) setLocked(false);
      });
    const lock = () => setLocked(true);
    window.addEventListener(WARD_LOCKED, lock);
    return () => {
      active = false;
      window.removeEventListener(WARD_LOCKED, lock);
    };
  }, []);

  if (locked === null) {
    return (
      <div className="flex justify-center py-16">
        <Spinner aria-label={t("loading")} />
      </div>
    );
  }
  return (
    <>
      {locked && <WardUnlock onUnlocked={() => setLocked(false)} />}
      {/* The page mounts only once the ward is open, so its first requests succeed. */}
      {opened && <div hidden={locked}>{children}</div>}
    </>
  );
}

/** One calm card like the login page: the shared ward code, nothing else. */
function WardUnlock({ onUnlocked }: { onUnlocked: () => void }) {
  const { t } = useTranslation();
  const [token, setToken] = useState("");
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!token || busy) return;
    setBusy(true);
    setError(null);
    try {
      await post<WardStatus>("/auth/ward", { token });
      setToken("");
      onUnlocked();
    } catch (e) {
      setError(errorCode(e));
      setToken("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex w-full max-w-sm flex-col gap-6 py-4 sm:py-10">
      <Card>
        <CardHeader className="text-center">
          <CardTitle className="font-serif text-2xl">{t("ward.title")}</CardTitle>
          <CardDescription>{t("ward.description")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit}>
            <FieldGroup>
              <Field>
                <FieldLabel htmlFor="ward-code">{t("ward.code")}</FieldLabel>
                <InputGroup>
                  <InputGroupInput
                    id="ward-code"
                    type={visible ? "text" : "password"}
                    autoComplete="off"
                    autoFocus
                    required
                    value={token}
                    onChange={(e) => setToken(e.target.value)}
                  />
                  <InputGroupAddon align="inline-end">
                    <InputGroupButton
                      size="icon-xs"
                      aria-label={visible ? t("login.hide_password") : t("login.show_password")}
                      aria-pressed={visible}
                      onClick={() => setVisible((v) => !v)}
                    >
                      {visible ? <EyeOffIcon /> : <EyeIcon />}
                    </InputGroupButton>
                  </InputGroupAddon>
                </InputGroup>
              </Field>
              {error && <ErrorAlert code={error} />}
              <Field>
                <Button type="submit" size="lg" disabled={busy || !token}>
                  {busy && <Spinner aria-label={t("loading")} />}
                  {t("ward.unlock")}
                </Button>
              </Field>
            </FieldGroup>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
