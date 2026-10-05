"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { setLanguage, useLocale } from "@/components/providers";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/calculate", key: "nav.calculate" },
  { href: "/check", key: "nav.check" },
  { href: "/cross-check", key: "nav.cross_check" },
  { href: "/office", key: "nav.office" },
] as const;

export function AppShell({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const locale = useLocale();
  const pathname = usePathname();
  return (
    <div className="flex min-h-screen flex-col">
      <div className="bg-demo px-4 py-1.5 text-center text-sm font-semibold text-white" role="note">
        {t("demo_banner")}
      </div>
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
          <Link href="/" className="text-lg font-bold text-primary">
            Doseframe
          </Link>
          <nav aria-label={t("nav.label")} className="flex flex-wrap gap-1">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={pathname.startsWith(item.href) ? "page" : undefined}
                className={cn(
                  "rounded-md px-3 py-2 text-sm font-medium hover:bg-muted",
                  pathname.startsWith(item.href) && "bg-primary/10 text-primary",
                )}
              >
                {t(item.key)}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex gap-1" role="group" aria-label={t("language")}>
            {(["de", "en"] as const).map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => setLanguage(l)}
                aria-pressed={locale === l}
                className={cn(
                  "rounded px-2 py-1 text-sm font-semibold uppercase",
                  locale === l ? "bg-primary text-primary-foreground" : "hover:bg-muted",
                )}
              >
                {l}
              </button>
            ))}
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-6">{children}</main>
      <footer className="border-t px-4 py-3 text-center text-xs text-muted-foreground">
        {t("footer")}
      </footer>
    </div>
  );
}
