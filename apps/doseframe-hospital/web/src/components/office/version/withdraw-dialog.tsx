"use client";

import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Hint } from "@/components/hint";
import type { Detail } from "@/components/office/version/types";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import type { Act } from "@/hooks/use-action";
import { post } from "@/lib/api";

/** Withdrawing stops the version on the ward at once, so it asks for confirmation first. */
export function WithdrawDialog({
  detail,
  act,
  open,
  onOpenChange,
}: {
  detail: Detail;
  act: Act;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { t } = useTranslation();
  const [reason, setReason] = useState("");
  const [fallback, setFallback] = useState("");
  return (
    <AlertDialog open={open} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="flex items-center gap-1">
            {t("office.withdraw")}
            <Hint topic="withdraw" />
          </AlertDialogTitle>
          <AlertDialogDescription>{t("office.withdraw_hint")}</AlertDialogDescription>
        </AlertDialogHeader>
        <FieldGroup>
          <Field>
            <FieldLabel htmlFor="withdraw-reason">{t("office.reason")}</FieldLabel>
            <Textarea id="withdraw-reason" value={reason} onChange={(e) => setReason(e.target.value)} />
          </Field>
          <Field>
            <FieldLabel htmlFor="fallback">{t("office.fallback")}</FieldLabel>
            <Input id="fallback" value={fallback} onChange={(e) => setFallback(e.target.value)} />
            <FieldDescription>{t("office.fallback_text")}</FieldDescription>
          </Field>
        </FieldGroup>
        <AlertDialogFooter>
          <AlertDialogCancel>{t("office.cancel")}</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={!reason.trim()}
            onClick={() =>
              act(() => post(`/versions/${detail.id}/withdraw`, { reason, fallback_note: fallback }), t("office.withdrawn"))
            }
          >
            {t("office.withdraw")}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
