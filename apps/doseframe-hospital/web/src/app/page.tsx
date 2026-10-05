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
    <div className="flex flex-col gap-10">
      <div className="flex flex-col gap-3">
        <h1 className="text-4xl font-semibold sm:text-5xl">{t("home.title")}</h1>
        <p className="max-w-xl text-lg text-muted-foreground">{t("home.lead")}</p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        {tiles.map(({ href, icon: Icon, title, text }) => (
          <Link
            key={href}
            href={href}
            className="group flex flex-col gap-3 rounded-xl border bg-card p-6 shadow-xs transition-colors hover:border-primary/50"
          >
            <Icon aria-hidden className="size-6 text-primary" strokeWidth={1.75} />
            <span className="font-serif text-xl font-semibold">{title}</span>
            <span className="text-sm leading-relaxed text-muted-foreground">{text}</span>
            <span className="mt-2 flex items-center gap-1 text-sm font-medium text-primary">
              {t("home.start")}
              <ArrowRight aria-hidden className="size-4 transition-transform group-hover:translate-x-0.5" />
            </span>
          </Link>
        ))}
      </div>
      <p className="border-t pt-6 text-sm leading-relaxed text-muted-foreground">
        {t("home.limits")}{" "}
        <Link href="/office" className="font-medium text-primary underline-offset-4 hover:underline">
          {t("home.office_link")}
        </Link>
      </p>
    </div>
  );
}
