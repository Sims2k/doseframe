"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { type Account, useAccount } from "@/components/office/gate";
import { initials } from "@/components/session";
import { Alert } from "@/components/ui/alert";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldGroup, FieldLabel, FieldLegend, FieldSet } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { ApiError, api, patch, post } from "@/lib/api";
import { cn } from "@/lib/utils";

const ROLES = ["editor", "approver", "admin"] as const;
const EMPTY = { username: "", display_name: "", password: "", roles: [] as string[] };

const toggled = (roles: string[], role: string, on: boolean) =>
  on ? [...roles, role] : roles.filter((r) => r !== role);

export default function UsersPage() {
  const { t } = useTranslation();
  const { account } = useAccount();
  const [users, setUsers] = useState<Account[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY);

  const load = useCallback(() => {
    api<Account[]>("/users")
      .then(setUsers)
      .catch((e: unknown) => setError(e instanceof ApiError && e.body ? e.body.error.message : t("errors.generic")));
  }, [t]);
  useEffect(load, [load]);

  const run = async (action: () => Promise<unknown>, done: string) => {
    setError(null);
    try {
      await action();
      load();
      toast.success(done);
    } catch (e) {
      setError(e instanceof ApiError && e.body ? e.body.error.message : t("errors.generic"));
    }
  };

  if (!account.roles.includes("admin")) return <Alert variant="destructive">{t("office.admin_only")}</Alert>;
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-1">
        <h1 className="text-3xl font-semibold">{t("office.users")}</h1>
        <p className="text-sm text-muted-foreground">{t("office.users_hint")}</p>
      </div>
      {error && <Alert variant="destructive">{error}</Alert>}
      <ul className="divide-y rounded-xl border bg-card" aria-label={t("office.users")}>
        {users.map((u) => (
          <li
            key={u.id}
            className={cn("flex flex-wrap items-center gap-x-6 gap-y-3 px-4 py-3", !u.active && "opacity-60")}
          >
            <div className="flex min-w-48 flex-1 items-center gap-3">
              <Avatar className="size-9">
                <AvatarFallback className="bg-accent text-xs font-semibold text-accent-foreground">
                  {initials(u.display_name)}
                </AvatarFallback>
              </Avatar>
              <div className="grid leading-tight">
                <span className="font-medium">{u.display_name}</span>
                <span className="font-mono text-xs text-muted-foreground">{u.username}</span>
              </div>
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-2" role="group" aria-label={`${t("office.roles")}: ${u.display_name}`}>
              {ROLES.map((r) => (
                <Field key={r} orientation="horizontal" className="w-auto gap-2">
                  <Checkbox
                    id={`${u.id}-${r}`}
                    checked={u.roles.includes(r)}
                    onCheckedChange={(on) =>
                      run(
                        () => patch(`/users/${u.id}`, { roles: toggled(u.roles, r, on === true) }),
                        t("office.user_updated", { name: u.display_name }),
                      )
                    }
                  />
                  <FieldLabel htmlFor={`${u.id}-${r}`} className="font-normal">
                    {t(`roles.${r}`)}
                  </FieldLabel>
                </Field>
              ))}
            </div>
            <Field orientation="horizontal" className="w-auto gap-2">
              <Switch
                id={`${u.id}-active`}
                checked={u.active}
                disabled={u.id === account.id}
                onCheckedChange={(on) =>
                  run(
                    () => patch(`/users/${u.id}`, { active: on }),
                    t("office.user_updated", { name: u.display_name }),
                  )
                }
              />
              <FieldLabel htmlFor={`${u.id}-active`} className="font-normal">
                {t("office.active")}
              </FieldLabel>
            </Field>
          </li>
        ))}
      </ul>
      <Card>
        <CardHeader>
          <CardTitle>{t("office.new_user")}</CardTitle>
          <CardDescription>{t("office.new_user_hint")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void run(async () => {
                await post("/users", form);
                setForm(EMPTY);
              }, t("office.user_created", { name: form.display_name }));
            }}
          >
            <FieldGroup>
              <div className="grid gap-4 sm:grid-cols-2">
                {(["display_name", "username", "password"] as const).map((field) => (
                  <Field key={field}>
                    <FieldLabel htmlFor={field}>{t(`office.${field}`)}</FieldLabel>
                    <Input
                      id={field}
                      type={field === "password" ? "password" : "text"}
                      autoComplete={field === "password" ? "new-password" : "off"}
                      value={form[field]}
                      onChange={(e) => setForm({ ...form, [field]: e.target.value })}
                    />
                  </Field>
                ))}
              </div>
              <FieldSet>
                <FieldLegend variant="label">{t("office.roles")}</FieldLegend>
                <div className="flex flex-wrap gap-x-5 gap-y-2">
                  {ROLES.map((r) => (
                    <Field key={r} orientation="horizontal" className="w-auto gap-2">
                      <Checkbox
                        id={`new-${r}`}
                        checked={form.roles.includes(r)}
                        onCheckedChange={(on) => setForm({ ...form, roles: toggled(form.roles, r, on === true) })}
                      />
                      <FieldLabel htmlFor={`new-${r}`} className="font-normal">
                        {t(`roles.${r}`)}
                      </FieldLabel>
                    </Field>
                  ))}
                </div>
              </FieldSet>
              <div>
                <Button type="submit" disabled={!form.username || !form.display_name || !form.password}>
                  {t("office.create_user")}
                </Button>
              </div>
            </FieldGroup>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
