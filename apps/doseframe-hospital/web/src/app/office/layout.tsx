"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { OfficeGate, useAccount } from "@/components/office/gate";
import { Button } from "@/components/ui/button";

export default function OfficeLayout({ children }: { children: ReactNode }) {
  return (
    <OfficeGate>
      <OfficeBar />
      {children}
    </OfficeGate>
  );
}

function OfficeBar() {
  const { t } = useTranslation();
  const { account, logout } = useAccount();
  return (
    <div className="mb-5 flex flex-wrap items-center gap-3 border-b pb-3 text-sm">
      <Link href="/office" className="font-semibold text-primary">
        {t("office.title")}
      </Link>
      {account.roles.includes("admin") && (
        <Link href="/office/users" className="text-primary">
          {t("office.users")}
        </Link>
      )}
      <span className="ml-auto text-muted-foreground">
        {account.display_name} ({account.roles.map((r) => t(`roles.${r}`)).join(", ")})
      </span>
      <Button size="sm" variant="ghost" onClick={logout}>
        {t("office.logout")}
      </Button>
    </div>
  );
}
