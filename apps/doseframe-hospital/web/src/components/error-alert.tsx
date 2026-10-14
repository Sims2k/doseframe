"use client";

import { useTranslation } from "react-i18next";
import { Alert, AlertDescription } from "@/components/ui/alert";

/** A failed request, in the person's language. The code comes from errorCode() in lib/api. */
export function ErrorAlert({ code }: { code: string }) {
  const { t } = useTranslation();
  return (
    <Alert variant="destructive">
      <AlertDescription>{t(`errors.${code}`, { defaultValue: t("errors.generic") })}</AlertDescription>
    </Alert>
  );
}
