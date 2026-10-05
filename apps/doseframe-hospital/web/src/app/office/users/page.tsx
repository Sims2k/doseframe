"use client";

import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { type Account, useAccount } from "@/components/office/gate";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, api, patch, post } from "@/lib/api";

const ROLES = ["editor", "approver", "admin"] as const;

export default function UsersPage() {
  const { t } = useTranslation();
  const { account } = useAccount();
  const [users, setUsers] = useState<Account[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ username: "", display_name: "", password: "", roles: [] as string[] });

  const load = useCallback(() => {
    api<Account[]>("/users")
      .then(setUsers)
      .catch((e: unknown) => setError(e instanceof ApiError && e.body ? e.body.error.message : t("errors.generic")));
  }, [t]);
  useEffect(load, [load]);

  const run = async (action: () => Promise<unknown>) => {
    setError(null);
    try {
      await action();
      load();
    } catch (e) {
      setError(e instanceof ApiError && e.body ? e.body.error.message : t("errors.generic"));
    }
  };

  if (!account.roles.includes("admin")) return <Alert variant="destructive">{t("office.admin_only")}</Alert>;
  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-3xl font-semibold">{t("office.users")}</h1>
      <p className="text-sm text-muted-foreground">{t("office.users_hint")}</p>
      {error && <Alert variant="destructive">{error}</Alert>}
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("office.username")}</TableHead>
            <TableHead>{t("office.display_name")}</TableHead>
            <TableHead>{t("office.roles")}</TableHead>
            <TableHead>{t("office.active")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {users.map((u) => (
            <TableRow key={u.id}>
              <TableCell className="font-mono">{u.username}</TableCell>
              <TableCell>{u.display_name}</TableCell>
              <TableCell>
                <div className="flex flex-wrap gap-3">
                  {ROLES.map((r) => (
                    <label key={r} className="flex items-center gap-1 text-sm">
                      <input
                        type="checkbox"
                        checked={u.roles.includes(r)}
                        onChange={(e) =>
                          run(() =>
                            patch(`/users/${u.id}`, {
                              roles: e.target.checked ? [...u.roles, r] : u.roles.filter((x) => x !== r),
                            }),
                          )
                        }
                      />
                      {t(`roles.${r}`)}
                    </label>
                  ))}
                </div>
              </TableCell>
              <TableCell>
                <input
                  type="checkbox"
                  aria-label={t("office.active")}
                  checked={u.active}
                  disabled={u.id === account.id}
                  onChange={(e) => run(() => patch(`/users/${u.id}`, { active: e.target.checked }))}
                />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <Card>
        <CardHeader>
          <CardTitle>{t("office.new_user")}</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 sm:grid-cols-2">
          {(["username", "display_name", "password"] as const).map((field) => (
            <div key={field} className="flex flex-col gap-1.5">
              <Label htmlFor={field}>{t(`office.${field}`)}</Label>
              <Input
                id={field}
                type={field === "password" ? "password" : "text"}
                autoComplete={field === "password" ? "new-password" : "off"}
                value={form[field]}
                onChange={(e) => setForm({ ...form, [field]: e.target.value })}
              />
            </div>
          ))}
          <div className="flex flex-wrap items-center gap-3">
            {ROLES.map((r) => (
              <label key={r} className="flex items-center gap-1 text-sm">
                <input
                  type="checkbox"
                  checked={form.roles.includes(r)}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      roles: e.target.checked ? [...form.roles, r] : form.roles.filter((x) => x !== r),
                    })
                  }
                />
                {t(`roles.${r}`)}
              </label>
            ))}
          </div>
          <div className="sm:col-span-2">
            <Button
              onClick={() =>
                run(async () => {
                  await post("/users", form);
                  setForm({ username: "", display_name: "", password: "", roles: [] });
                })
              }
            >
              {t("office.create_user")}
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
