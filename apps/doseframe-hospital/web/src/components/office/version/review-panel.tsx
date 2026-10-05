"use client";

import { CheckCircle2Icon, CircleIcon } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Hint } from "@/components/hint";
import type { Detail } from "@/components/office/version/types";
import { ResponsiveDialog } from "@/components/responsive-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { Act } from "@/hooks/use-action";
import { post } from "@/lib/api";
import { cn } from "@/lib/utils";

/** The four-eyes review: why approval is or is not possible, then approve or reject. */
export function ReviewPanel({ detail, act }: { detail: Detail; act: Act }) {
  const { t } = useTranslation();
  // The server's date, not the browser's: around midnight the two differ.
  const [date, setDate] = useState(detail.today);
  const [rejecting, setRejecting] = useState(false);
  const [rejectReason, setRejectReason] = useState("");
  const reasons = detail.approval_reasons;
  const may = Object.values(reasons).every(Boolean);
  return (
    <Card className="border-primary/40">
      <CardHeader>
        <CardTitle className="flex items-center gap-1">
          {t("office.review")}
          <Hint topic="four_eyes" />
        </CardTitle>
        <CardDescription>{t("office.review_hint")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        <ul className="grid gap-2 sm:grid-cols-2">
          {(Object.keys(reasons) as (keyof typeof reasons)[]).map((key) => (
            <li
              key={key}
              className={cn(
                "flex items-start gap-2 rounded-lg border px-3 py-2 text-sm",
                reasons[key] ? "border-success/30 bg-success-soft/50" : "border-destructive/30 bg-destructive/5",
              )}
            >
              {reasons[key] ? (
                <CheckCircle2Icon className="mt-0.5 size-4 shrink-0 text-success" />
              ) : (
                <CircleIcon className="mt-0.5 size-4 shrink-0 text-destructive" />
              )}
              {t(`office.why.${key}`)}
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap items-end gap-3">
          {may && (
            <>
              <Field className="w-auto">
                <FieldLabel htmlFor="effective" className="flex items-center gap-1">
                  {t("office.effective_from")}
                  <Hint topic="effective_from" className="-my-1" />
                </FieldLabel>
                <Input id="effective" type="date" className="w-44" min={detail.today} value={date} onChange={(e) => setDate(e.target.value)} />
              </Field>
              <Button onClick={() => act(() => post(`/versions/${detail.id}/approve`, { effective_from: date }), t("office.approved"))}>
                {t("office.approve")}
              </Button>
            </>
          )}
          <Button variant="outline" onClick={() => setRejecting(true)}>
            {t("office.reject")}
          </Button>
        </div>
      </CardContent>
      <ResponsiveDialog
        open={rejecting}
        onOpenChange={setRejecting}
        title={t("office.reject")}
        description={t("office.reject_text")}
        onSubmit={async (event) => {
          event.preventDefault();
          const ok = await act(() => post(`/versions/${detail.id}/reject`, { reason: rejectReason }), t("office.rejected"));
          if (ok) setRejecting(false);
        }}
        footer={
          <Button type="submit" disabled={!rejectReason.trim()}>
            {t("office.reject")}
          </Button>
        }
      >
        <Field>
          <FieldLabel htmlFor="reject">{t("office.reject_reason")}</FieldLabel>
          <Textarea id="reject" value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} />
        </Field>
      </ResponsiveDialog>
    </Card>
  );
}
