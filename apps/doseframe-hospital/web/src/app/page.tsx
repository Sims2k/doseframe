"use client";

import { ArrowRight, Gauge, Syringe } from "lucide-react";
import Link from "next/link";
import { useTranslation } from "react-i18next";

export default function Home() {
  const { t } = useTranslation();
  const tiles = [
    { href: "/calculate", icon: Syringe, title: t("home.calculate_title"), text: t("home.calculate_text") },
    { href: "/check", icon: Gauge, title: t("home.check_title"), text: t("home.check_text") },
  ];
  return (
    <div className="flex flex-col gap-8">
      <div className="max-w-2xl">
        <h1 className="text-3xl font-semibold tracking-tight">{t("home.title")}</h1>
        <p className="mt-2 text-muted-foreground">{t("home.lead")}</p>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        {tiles.map(({ href, icon: Icon, title, text }) => (
          <Link
            key={href}
            href={href}
            className="group flex flex-col gap-4 rounded-2xl border border-border/70 bg-card p-6 shadow-[0_1px_3px_rgba(16,25,24,0.06)] transition hover:border-primary/40 hover:shadow-md"
          >
            <span className="grid size-11 place-items-center rounded-xl bg-primary/10 text-primary">
              <Icon aria-hidden className="size-5" />
            </span>
            <span className="text-lg font-semibold tracking-tight">{title}</span>
            <span className="text-sm text-muted-foreground">{text}</span>
            <span className="mt-auto flex items-center gap-1 text-sm font-semibold text-primary">
              {t("home.start")} <ArrowRight aria-hidden className="size-4 transition group-hover:translate-x-0.5" />
            </span>
          </Link>
        ))}
      </div>
      <p className="text-sm text-muted-foreground">
        {t("home.limits")}{" "}
        <Link href="/office" className="font-medium text-primary hover:underline">
          {t("home.office_link")}
        </Link>
      </p>
    </div>
  );
}
