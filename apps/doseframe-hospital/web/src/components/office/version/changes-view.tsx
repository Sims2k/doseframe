"use client";

import { useTranslation } from "react-i18next";
import type { Change, Detail } from "@/components/office/version/types";
import { Card, CardContent, CardDescription, CardHeader } from "@/components/ui/card";
import { Empty, EmptyDescription, EmptyHeader, EmptyTitle } from "@/components/ui/empty";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";

/** What changed against the version this one is based on, field by field. */
export function ChangesView({ detail, diff }: { detail: Detail; diff: Change[] }) {
  const { t } = useTranslation();
  if (diff.length === 0) {
    return (
      <Empty className="border">
        <EmptyHeader>
          <EmptyTitle>{t("office.no_changes")}</EmptyTitle>
          <EmptyDescription>{t("office.no_changes_text")}</EmptyDescription>
        </EmptyHeader>
      </Empty>
    );
  }
  return (
    <Card className="gap-4">
      {detail.change_reason && (
        <CardHeader>
          <CardDescription>
            {t("office.reason")}: <span className="text-foreground">{detail.change_reason}</span>
          </CardDescription>
        </CardHeader>
      )}
      <CardContent>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("office.field")}</TableHead>
              <TableHead>{t("office.before")}</TableHead>
              <TableHead>{t("office.after")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {diff.map((c) => (
              <TableRow key={c.path}>
                <TableCell className="font-mono text-xs text-muted-foreground">{c.path}</TableCell>
                <TableCell className="text-muted-foreground line-through decoration-destructive/50">{c.before ?? "—"}</TableCell>
                <TableCell className="font-medium">{c.after ?? "—"}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
