"use client";

import { PlusIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { toast } from "sonner";
import { Hint } from "@/components/hint";
import { type Account, useAccount } from "@/components/office/gate";
import { initials } from "@/components/session";
import { Alert } from "@/components/ui/alert";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ResponsiveDialog } from "@/components/responsive-dialog";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Field,
  FieldContent,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
  FieldTitle,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { ApiError, api, patch, post } from "@/lib/api";
import { cn } from "@/lib/utils";

const ROLES = ["editor", "approver", "admin"] as const;

const toggled = (roles: string[], role: string, on: boolean) =>
  on ? [...roles, role] : roles.filter((r) => r !== role);

/**
 * The three roles as checkboxes: in one line on wider screens, stacked in a quiet box on phones,
 * so every label stays whole and every box is easy to hit.
 */
function RoleChecks({
  id,
  value,
  onChange,
  label,
  disabled,
}: {
  id: string;
  value: string[];
  onChange: (roles: string[]) => void;
  label: string;
  disabled?: boolean;
}) {
  const { t } = useTranslation();
  return (
    <div
      role="group"
      aria-label={label}
      className="flex flex-col gap-0.5 rounded-lg bg-muted/60 p-1 md:flex-row md:gap-5 md:bg-transparent md:p-0"
    >
      {ROLES.map((r) => (
        <Field
          key={r}
          orientation="horizontal"
          className="w-auto gap-3 rounded-md px-3 py-2.5 md:gap-2 md:p-0"
          data-disabled={disabled || undefined}
        >
          <Checkbox
            id={`${id}-${r}`}
            checked={value.includes(r)}
            disabled={disabled}
            onCheckedChange={(on) => onChange(toggled(value, r, on === true))}
          />
          <FieldLabel htmlFor={`${id}-${r}`} className="font-normal">
            {t(`roles.${r}`)}
          </FieldLabel>
        </Field>
      ))}
    </div>
  );
}

export default function UsersPage() {
  const { t } = useTranslation();
  const { account } = useAccount();
  const [users, setUsers] = useState<Account[] | null>(null);
  const [error, setError] = useState<string | null>(null);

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
      return true;
    } catch (e) {
      setError(e instanceof ApiError && e.body ? e.body.error.message : t("errors.generic"));
      return false;
    }
  };

  if (!account.roles.includes("admin")) return <Alert variant="destructive">{t("office.admin_only")}</Alert>;
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className="text-3xl font-semibold">{t("office.users")}</h1>
          <p className="flex items-center gap-1 text-sm text-muted-foreground">
            {t("office.users_hint")}
            <Hint topic="roles" />
          </p>
        </div>
        <NewAccountDialog run={run} />
      </div>
      {error && <Alert variant="destructive">{error}</Alert>}
      <ul className="divide-y rounded-xl border bg-card" aria-label={t("office.users")}>
        {users === null &&
          [0, 1, 2].map((i) => (
            <li key={i} className="flex items-center gap-3 px-4 py-4">
              <Skeleton className="size-9 rounded-full" />
              <div className="flex flex-col gap-1.5">
                <Skeleton className="h-4 w-36" />
                <Skeleton className="h-3 w-20" />
              </div>
            </li>
          ))}
        {users?.map((u) => (
          <li key={u.id} className="flex flex-col gap-3 px-4 py-4 md:flex-row md:items-center md:gap-6 md:py-3">
            <div className="flex min-w-0 flex-1 items-center gap-3">
              <Avatar className={cn("size-9", !u.active && "opacity-50")}>
                <AvatarFallback className="bg-accent text-xs font-semibold text-accent-foreground">
                  {initials(u.display_name)}
                </AvatarFallback>
              </Avatar>
              <div className={cn("grid min-w-0 flex-1 leading-tight", !u.active && "opacity-50")}>
                <span className="flex items-center gap-2 font-medium">
                  <span className="truncate">{u.display_name}</span>
                  {u.id === account.id && <Badge variant="secondary">{t("office.you")}</Badge>}
                </span>
                <span className="truncate font-mono text-xs text-muted-foreground">{u.username}</span>
              </div>
              <ActiveSwitch user={u} self={u.id === account.id} run={run} where="phone" />
            </div>
            <RoleChecks
              id={u.id}
              label={`${t("office.roles")}: ${u.display_name}`}
              value={u.roles}
              onChange={(roles) =>
                run(() => patch(`/users/${u.id}`, { roles }), t("office.user_updated", { name: u.display_name }))
              }
            />
            <ActiveSwitch user={u} self={u.id === account.id} run={run} where="desk" />
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted-foreground">{t("office.active_hint")}</p>
    </div>
  );
}

function ActiveSwitch({
  user,
  self,
  run,
  where,
}: {
  user: Account;
  self: boolean;
  run: (action: () => Promise<unknown>, done: string) => Promise<boolean>;
  /** The switch sits beside the name on phones and at the end of the row on wider screens. */
  where: "phone" | "desk";
}) {
  const { t } = useTranslation();
  return (
    <Field orientation="horizontal" className={cn("w-auto gap-2", where === "phone" ? "md:hidden" : "hidden md:flex")}>
      <FieldLabel htmlFor={`${user.id}-active-${where}`} className="text-xs font-normal text-muted-foreground">
        {t("office.active")}
      </FieldLabel>
      <Switch
        id={`${user.id}-active-${where}`}
        aria-label={`${t("office.active")}: ${user.display_name}`}
        checked={user.active}
        disabled={self}
        onCheckedChange={(on) =>
          run(
            () => patch(`/users/${user.id}`, { active: on }),
            t(on ? "office.user_activated" : "office.user_deactivated", { name: user.display_name }),
          )
        }
      />
    </Field>
  );
}

const EMPTY = { username: "", display_name: "", password: "", roles: [] as string[] };

function NewAccountDialog({ run }: { run: (action: () => Promise<unknown>, done: string) => Promise<boolean> }) {
  const { t } = useTranslation();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY);
  const short = form.password.length > 0 && form.password.length < 10;
  const ready = form.username && form.display_name && form.password.length >= 10;
  return (
    <ResponsiveDialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) setForm(EMPTY);
      }}
      trigger={
        <Button>
          <PlusIcon />
          {t("office.new_user")}
        </Button>
      }
      title={t("office.new_user")}
      description={t("office.new_user_hint")}
      onSubmit={async (event) => {
        event.preventDefault();
        if (!ready) return;
        const ok = await run(() => post("/users", form), t("office.user_created", { name: form.display_name }));
        if (ok) {
          setOpen(false);
          setForm(EMPTY);
        }
      }}
      footer={
        <Button type="submit" disabled={!ready}>
          {t("office.create_user")}
        </Button>
      }
    >
      <FieldGroup>
        <Field>
          <FieldLabel htmlFor="display_name">{t("office.display_name")}</FieldLabel>
          <Input
            id="display_name"
            autoComplete="off"
            value={form.display_name}
            onChange={(e) => setForm({ ...form, display_name: e.target.value })}
          />
        </Field>
        <Field>
          <FieldLabel htmlFor="username">{t("office.username")}</FieldLabel>
          <Input
            id="username"
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
          />
        </Field>
        <Field data-invalid={short || undefined}>
          <FieldLabel htmlFor="new-password">{t("office.password")}</FieldLabel>
          <Input
            id="new-password"
            type="password"
            autoComplete="new-password"
            aria-invalid={short || undefined}
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
          <FieldDescription>{t("office.password_rule")}</FieldDescription>
        </Field>
        <FieldSet>
          <FieldLegend variant="label">{t("office.roles")}</FieldLegend>
          <div className="flex flex-col gap-2">
            {ROLES.map((r) => (
              <FieldLabel key={r} htmlFor={`new-${r}`}>
                <Field orientation="horizontal">
                  <Checkbox
                    id={`new-${r}`}
                    checked={form.roles.includes(r)}
                    onCheckedChange={(on) => setForm({ ...form, roles: toggled(form.roles, r, on === true) })}
                  />
                  <FieldContent>
                    <FieldTitle>{t(`roles.${r}`)}</FieldTitle>
                    <FieldDescription>{t(`office.role_text.${r}`)}</FieldDescription>
                  </FieldContent>
                </Field>
              </FieldLabel>
            ))}
          </div>
        </FieldSet>
      </FieldGroup>
    </ResponsiveDialog>
  );
}
