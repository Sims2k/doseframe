"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { useAccount } from "@/components/office/gate";
import { StateBadge } from "@/components/office/state";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ApiError, api } from "@/lib/api";

type Overview = {
  protocol: { id: string; name: string };
  medication: { id: string; name: string };
  versions: {
    version_id: string;
    number: number;
    state: string;
    author: string;
    effective_from: string | null;
    review_due: string | null;
    review_overdue: boolean;
    fictitious: boolean;
  }[];
};

export default function OfficePage() {
  const { t } = useTranslation();
  const { account } = useAccount();
  const [rows, setRows] = useState<Overview[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<Overview[]>("/protocols")
      .then(setRows)
      .catch((e: unknown) => setError(e instanceof ApiError ? e.code : "network"));
  }, []);
  if (error) return <Alert variant="destructive">{t(`errors.${error}`, { defaultValue: t("errors.generic") })}</Alert>;
  if (!rows) return null;
  const overdue = rows.flatMap((r) => r.versions.filter((v) => v.review_overdue).map((v) => ({ r, v })));
  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-3xl font-semibold">{t("office.protocols")}</h1>
      {account.roles.includes("approver") && overdue.length > 0 && (
        <Alert variant="warning">
          <strong>{t("office.overdue_title")}</strong>
          <ul className="mt-1 list-disc pl-5">
            {overdue.map(({ r, v }) => (
              <li key={v.version_id}>
                <Link className="underline" href={`/office/versions/${v.version_id}`}>
                  {r.protocol.name} · {t("version_short", { number: v.number })}
                </Link>{" "}
                ({t("office.review_due")}: {v.review_due})
              </li>
            ))}
          </ul>
        </Alert>
      )}
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("medication")}</TableHead>
            <TableHead>{t("cross.protocol")}</TableHead>
            <TableHead>{t("office.versions")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.protocol.id}>
              <TableCell>{row.medication.name}</TableCell>
              <TableCell className="font-medium">{row.protocol.name}</TableCell>
              <TableCell>
                <ul className="flex flex-wrap gap-2">
                  {row.versions.map((v) => (
                    <li key={v.version_id}>
                      <Link
                        href={`/office/versions/${v.version_id}`}
                        className="inline-flex items-center gap-1.5 rounded-md border px-2 py-1 hover:bg-muted"
                      >
                        <span className="font-mono">v{v.number}</span>
                        <StateBadge state={v.state} />
                        {v.review_overdue && <Badge variant="warning">{t("review_overdue")}</Badge>}
                      </Link>
                    </li>
                  ))}
                </ul>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
