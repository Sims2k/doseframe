"use client";

import { FileTextIcon, LogInIcon, LogOutIcon, MenuIcon, UsersIcon } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";
import { useTranslation } from "react-i18next";
import { setLanguage, useLocale } from "@/components/providers";
import { canWorkOnProtocols, initials, isAdmin, useSession } from "@/components/session";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/calculate", key: "nav.calculate" },
  { href: "/check", key: "nav.check" },
  { href: "/cross-check", key: "nav.cross_check" },
  { href: "/office", key: "nav.office" },
] as const;

function Wordmark() {
  return (
    <Link href="/" className="flex items-center gap-2.5">
      <svg aria-hidden viewBox="0 0 32 32" className="size-7 text-primary">
        <rect x="11" y="3" width="10" height="4" rx="1.5" fill="currentColor" opacity="0.35" />
        <rect x="9" y="7" width="14" height="20" rx="4" fill="currentColor" />
        <rect x="13" y="13" width="6" height="10" rx="2" fill="var(--primary-foreground)" opacity="0.9" />
      </svg>
      <span className="font-serif text-xl font-semibold tracking-tight">Doseframe</span>
    </Link>
  );
}

function LanguageSwitch() {
  const { t } = useTranslation();
  const locale = useLocale();
  return (
    <ToggleGroup
      type="single"
      size="sm"
      variant="outline"
      value={locale}
      onValueChange={(v) => v && setLanguage(v as "de" | "en")}
      aria-label={t("language")}
    >
      <ToggleGroupItem value="de" aria-label="Deutsch" className="px-2.5 text-xs font-semibold">
        DE
      </ToggleGroupItem>
      <ToggleGroupItem value="en" aria-label="English" className="px-2.5 text-xs font-semibold">
        EN
      </ToggleGroupItem>
    </ToggleGroup>
  );
}

/** The signed-in person as an avatar; the menu holds everything about the account. */
function UserMenu() {
  const { t } = useTranslation();
  const { account, signOut } = useSession();
  const pathname = usePathname();
  if (account === undefined) return <div className="size-9" />;
  if (account === null) {
    if (pathname === "/login") return null;
    return (
      <Button variant="ghost" size="sm" asChild>
        <Link href="/login">
          <LogInIcon />
          <span className="hidden sm:inline">{t("office.login")}</span>
        </Link>
      </Button>
    );
  }
  const roles = account.roles.map((r) => t(`roles.${r}`)).join(" · ");
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="rounded-full" aria-label={t("account.menu", { name: account.display_name })}>
          <Avatar className="size-8">
            <AvatarFallback className="bg-primary text-xs font-semibold text-primary-foreground">
              {initials(account.display_name)}
            </AvatarFallback>
          </Avatar>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-60">
        <DropdownMenuLabel className="p-0 font-normal">
          <div className="flex items-center gap-3 px-2 py-2">
            <Avatar className="size-9">
              <AvatarFallback className="bg-accent text-sm font-semibold text-accent-foreground">
                {initials(account.display_name)}
              </AvatarFallback>
            </Avatar>
            <div className="grid flex-1 leading-tight">
              <span className="truncate font-medium">{account.display_name}</span>
              <span className="truncate text-xs text-muted-foreground">{roles}</span>
            </div>
          </div>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuGroup>
          {canWorkOnProtocols(account) && (
            <DropdownMenuItem asChild>
              <Link href="/office">
                <FileTextIcon />
                {t("office.protocols")}
              </Link>
            </DropdownMenuItem>
          )}
          {isAdmin(account) && (
            <DropdownMenuItem asChild>
              <Link href="/office/users">
                <UsersIcon />
                {t("office.users")}
              </Link>
            </DropdownMenuItem>
          )}
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onSelect={() => {
            // Office pages send the person to the login page and back here afterwards.
            void signOut();
          }}
        >
          <LogOutIcon />
          {t("office.logout")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const { t } = useTranslation();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const active = (href: string) => pathname.startsWith(href);

  return (
    <div className="flex min-h-screen flex-col">
      <div className="bg-demo px-4 py-1 text-center text-xs font-medium tracking-wide text-white print:bg-transparent print:text-black" role="note">
        <span className="hidden sm:inline">{t("demo_banner")}</span>
        <span className="sm:hidden">{t("demo_banner_short")}</span>
      </div>
      <header className="sticky top-0 z-20 border-b bg-background/85 backdrop-blur-md print:hidden">
        <div className="mx-auto flex h-16 max-w-5xl items-center gap-8 px-4 sm:px-6">
          <Wordmark />
          <nav aria-label={t("nav.label")} className="hidden items-center gap-1 lg:flex">
            {NAV.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active(item.href) ? "page" : undefined}
                className={cn(
                  "relative whitespace-nowrap rounded-md px-3 py-2 text-sm text-muted-foreground transition-colors hover:text-foreground",
                  active(item.href) &&
                    "text-foreground after:absolute after:inset-x-3 after:-bottom-[13px] after:h-0.5 after:rounded-full after:bg-primary",
                )}
              >
                {t(item.key)}
              </Link>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <div className="hidden lg:block">
              <LanguageSwitch />
            </div>
            <UserMenu />
            <Sheet open={open} onOpenChange={setOpen}>
              <SheetTrigger asChild>
                <Button variant="ghost" size="icon" className="lg:hidden" aria-label={t("nav.open")}>
                  <MenuIcon />
                </Button>
              </SheetTrigger>
              <SheetContent side="right" className="w-72" closeLabel={t("close")}>
                <SheetHeader>
                  <SheetTitle className="font-serif">Doseframe</SheetTitle>
                </SheetHeader>
                <nav aria-label={t("nav.label")} className="flex flex-col gap-1 px-4">
                  {NAV.map((item) => (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setOpen(false)}
                      aria-current={active(item.href) ? "page" : undefined}
                      className={cn(
                        "rounded-md px-3 py-3 text-base",
                        active(item.href) ? "bg-accent font-medium text-accent-foreground" : "hover:bg-muted",
                      )}
                    >
                      {t(item.key)}
                    </Link>
                  ))}
                </nav>
                <div className="mt-auto border-t p-4">
                  <LanguageSwitch />
                </div>
              </SheetContent>
            </Sheet>
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 py-8 sm:px-6 sm:py-12 print:py-4">{children}</main>
      <footer className="mx-auto w-full max-w-3xl px-4 pb-8 text-xs leading-relaxed text-muted-foreground sm:px-6 print:hidden">
        {t("footer")}
      </footer>
    </div>
  );
}
