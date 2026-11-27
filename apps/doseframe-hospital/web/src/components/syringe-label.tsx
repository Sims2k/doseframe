"use client";

import { PrinterIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { createPortal, flushSync } from "react-dom";
import { useTranslation } from "react-i18next";
import { useLocale } from "@/components/providers";
import { Button } from "@/components/ui/button";
import type { Quantity } from "@/lib/api";
import { formatDateTime } from "@/lib/dates";
import { formatQuantity } from "@/lib/numbers";

type LabelData = {
  drug: string;
  protocol: string;
  concentration: Quantity | null;
  diluent: string | null;
} & (
  | { kind: "infusion"; drugAmount: Quantity | null; finalVolume: Quantity | null; calculated: Quantity; setting: Quantity | null }
  | { kind: "single_dose"; amount: Quantity; volume: Quantity }
);

const PRINT_TARGET = "syringe-label";

function clearPrintTarget() {
  if (document.documentElement.dataset.printTarget === PRINT_TARGET) {
    delete document.documentElement.dataset.printTarget;
  }
}

export function PrintSyringeLabel({ data }: { data: LabelData | null }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const [printedAt, setPrintedAt] = useState<string | null>(null);
  useEffect(() => clearPrintTarget, []);
  const q = (value: Quantity | null) => formatQuantity(value, locale, 12);

  function print() {
    if (!data) return;
    flushSync(() => setPrintedAt(new Date().toISOString()));
    document.documentElement.dataset.printTarget = PRINT_TARGET;
    window.addEventListener("afterprint", clearPrintTarget, { once: true });
    window.print();
  }

  return (
    <>
      <Button variant="ghost" size="lg" disabled={!data} onClick={print}>
        <PrinterIcon />
        {t("syringe_label.print")}
      </Button>
      {data && printedAt && createPortal(
        <article data-syringe-label="" data-testid="syringe-label">
          <strong className="syringe-label-warning">{t("syringe_label.fictitious")}</strong>
          <strong>{data.drug}</strong>
          <span>{data.protocol}</span>
          {data.kind === "infusion" && data.drugAmount && data.finalVolume ? (
            <span>{q(data.drugAmount)} / {q(data.finalVolume)} = {q(data.concentration)}{data.diluent ? " · " + data.diluent : ""}</span>
          ) : (
            <span>{q(data.concentration)}{data.diluent ? " · " + data.diluent : ""}</span>
          )}
          {data.kind === "infusion" ? (
            <>
              <span>{t("result.pump")} <strong>{q(data.calculated)}</strong></span>
              <span>{data.setting ? <>{t("cross.intended")} <strong>{q(data.setting)}</strong></> : t("cross.no_setting")}</span>
            </>
          ) : (
            <strong>{q(data.amount)} · {q(data.volume)}</strong>
          )}
          <span>{formatDateTime(printedAt, locale)}</span>
          <span>{t("single.chosen_by")} ____ · {t("syringe_label.checked_by")} ____ <span aria-hidden="true">□</span></span>
        </article>,
        document.body,
      )}
    </>
  );
}
