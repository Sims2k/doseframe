"use client";

import { CheckCircle2Icon, SaveIcon, SendIcon, XCircleIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import type { Evaluation } from "@/components/office/protocol-form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

/** Save and submit stay in reach while scrolling through a long protocol. */
export function EditBar({
  dirty,
  evaluation,
  onSave,
  onSubmit,
}: {
  dirty: boolean;
  evaluation: Evaluation | null;
  onSave: () => void;
  onSubmit: () => void;
}) {
  const { t } = useTranslation();
  const ready = evaluation?.submittable ?? false;
  return (
    <div className="fixed inset-x-0 bottom-0 z-30 border-t bg-background/90 backdrop-blur-md print:hidden">
      <div className="mx-auto flex max-w-3xl flex-wrap items-center gap-3 px-4 py-3 sm:px-6">
        <div className="flex min-w-0 flex-1 items-center gap-2 text-sm">
          {ready ? (
            <CheckCircle2Icon className="size-4 shrink-0 text-success" />
          ) : (
            <XCircleIcon className="size-4 shrink-0 text-destructive" />
          )}
          <span className="truncate">{ready ? t("office.ready_to_submit") : t("office.not_ready")}</span>
          {dirty && <Badge variant="soft">{t("office.unsaved")}</Badge>}
        </div>
        <div className="flex w-full gap-2 sm:w-auto">
          <Button variant="outline" className="flex-1 sm:flex-none" onClick={onSave}>
            <SaveIcon />
            <span className="sm:hidden">{t("office.save_short")}</span>
            <span className="hidden sm:inline">{t("office.save")}</span>
          </Button>
          <Button className="flex-1 sm:flex-none" disabled={!ready} onClick={onSubmit}>
            <SendIcon />
            <span className="sm:hidden">{t("office.submit_short")}</span>
            <span className="hidden sm:inline">{t("office.submit")}</span>
          </Button>
        </div>
      </div>
    </div>
  );
}
