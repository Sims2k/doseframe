"use client";

import Link from "next/link";
import { useTranslation } from "react-i18next";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function Home() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-bold">{t("home.title")}</h1>
        <p className="mt-1 text-muted-foreground">{t("home.lead")}</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>{t("home.calculate_title")}</CardTitle>
            <CardDescription>{t("home.calculate_text")}</CardDescription>
          </CardHeader>
          <CardContent>
            <Link href="/calculate" className={buttonVariants({ size: "lg" })}>
              {t("nav.calculate")}
            </Link>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>{t("home.check_title")}</CardTitle>
            <CardDescription>{t("home.check_text")}</CardDescription>
          </CardHeader>
          <CardContent>
            <Link href="/check" className={buttonVariants({ size: "lg", variant: "outline" })}>
              {t("nav.check")}
            </Link>
          </CardContent>
        </Card>
      </div>
      <p className="text-sm text-muted-foreground">{t("home.limits")}</p>
      <Link href="/office" className={buttonVariants({ variant: "link" })}>
        {t("home.office_link")}
      </Link>
    </div>
  );
}
