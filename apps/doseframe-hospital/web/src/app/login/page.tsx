"use client";

import { EyeIcon, EyeOffIcon } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { rememberedUsername, rememberUsername, useSession } from "@/components/session";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { InputGroup, InputGroupAddon, InputGroupButton, InputGroupInput } from "@/components/ui/input-group";
import { Spinner } from "@/components/ui/spinner";
import { ApiError } from "@/lib/api";

/** Only same-site paths are followed after signing in. */
function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/office";
}

export default function LoginPage() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}

/** Based on the shadcn login-03 block: one calm card, nothing else on the page competes. */
function LoginForm() {
  const { t } = useTranslation();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const { account, expired, signIn } = useSession();
  // useSearchParams keeps this form out of the static render, so the device's storage is readable.
  const [saved] = useState(rememberedUsername);
  const [username, setUsername] = useState(saved);
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(Boolean(saved));
  const [visible, setVisible] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    document.getElementById(saved ? "password" : "username")?.focus();
  }, [saved]);

  useEffect(() => {
    if (!account) return;
    // An administrator without a protocol role has nothing to do in the protocol list.
    const onlyAdmin = !account.roles.some((r) => r === "editor" || r === "approver");
    router.replace(onlyAdmin && next === "/office" ? "/office/users" : next);
  }, [account, next, router]);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(username.trim(), password);
      rememberUsername(remember ? username.trim() : null);
    } catch (e) {
      setError(e instanceof ApiError ? e.code : "network");
      setPassword("");
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto flex w-full max-w-sm flex-col gap-6 py-4 sm:py-10">
      <Card>
        <CardHeader className="text-center">
          <CardTitle className="font-serif text-2xl">{t("login.title")}</CardTitle>
          <CardDescription>{t("login.description")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit}>
            <FieldGroup>
              {expired && !error && (
                <Alert>
                  <AlertDescription>{t("errors.session_expired")}</AlertDescription>
                </Alert>
              )}
              <Field>
                <FieldLabel htmlFor="username">{t("office.username")}</FieldLabel>
                <Input
                  id="username"
                  autoComplete="username"
                  autoCapitalize="none"
                  spellCheck={false}
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="password">{t("office.password")}</FieldLabel>
                <InputGroup>
                  <InputGroupInput
                    id="password"
                    type={visible ? "text" : "password"}
                    autoComplete="current-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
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
              <Field orientation="horizontal">
                <Checkbox id="remember" checked={remember} onCheckedChange={(v) => setRemember(v === true)} />
                <FieldLabel htmlFor="remember" className="font-normal">
                  {t("login.remember")}
                </FieldLabel>
              </Field>
              {error && (
                <Alert variant="destructive">
                  <AlertDescription>{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</AlertDescription>
                </Alert>
              )}
              <Field>
                <Button type="submit" size="lg" disabled={busy || !username || !password}>
                  {busy && <Spinner />}
                  {t("office.login")}
                </Button>
              </Field>
            </FieldGroup>
          </form>
        </CardContent>
      </Card>
      <FieldDescription className="px-6 text-center">
        {t("login.no_login_needed")} <Link href="/calculate">{t("login.to_calculator")}</Link>
      </FieldDescription>
    </div>
  );
}
