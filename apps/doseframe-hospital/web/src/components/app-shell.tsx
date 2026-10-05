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
      <div className="bg-demo px-4 py-1 text-center text-xs font-semibold tracking-wide text-white" role="note">
        {t("demo_banner")}
      </div>
      <header className="sticky top-0 z-10 border-b border-border/70 bg-card/90 backdrop-blur">
        <div className="mx-auto flex max-w-5xl items-center gap-x-6 px-4 py-3">
          <Link href="/" className="flex items-center gap-2 text-base font-bold tracking-tight">
            <span aria-hidden className="grid size-7 place-items-center rounded-lg bg-primary text-sm text-primary-foreground">
              D
            </span>
            Doseframe
          </Link>
          <nav aria-label={t("nav.label")} className="flex min-w-0 gap-1 overflow-x-auto">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={pathname.startsWith(item.href) ? "page" : undefined}
                className={cn(
                  "whitespace-nowrap rounded-full px-3 py-1.5 text-sm font-medium text-muted-foreground hover:bg-muted hover:text-foreground",
                  pathname.startsWith(item.href) && "bg-foreground text-background hover:bg-foreground hover:text-background",
                )}
              >
                {t(item.key)}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex shrink-0 gap-0.5 rounded-full bg-muted p-0.5" role="group" aria-label={t("language")}>
            {(["de", "en"] as const).map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => setLanguage(l)}
                aria-pressed={locale === l}
                className={cn(
                  "rounded-full px-2.5 py-1 text-xs font-semibold uppercase",
                  locale === l ? "bg-card text-foreground shadow-sm" : "text-muted-foreground",
                )}
              >
                {l}
              </button>
            ))}
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-8">{children}</main>
      <footer className="px-4 py-4 text-center text-xs text-muted-foreground">
        {t("footer")}
      </footer>
    </div>
  );
}
