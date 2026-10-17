"use client";

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { api } from "@/lib/api";

/** Says so when the server runs on a database an update may reset (`/api/health`, V2-15). */
export function TestServerBanner() {
  const { t } = useTranslation();
  const [disposable, setDisposable] = useState(false);
  useEffect(() => {
    api<{ disposable?: boolean }>("/health")
      .then((h) => setDisposable(h.disposable === true))
      .catch(() => setDisposable(false));
  }, []);
  if (!disposable) return null;
  return (
    <Alert variant="warning" role="note">
      <AlertDescription>{t("office.test_server")}</AlertDescription>
    </Alert>
  );
}
