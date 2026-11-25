"use client";

import { ChevronDownIcon } from "lucide-react";
import { useTranslation } from "react-i18next";
import { Flag } from "@/components/flags";
import { setLanguage, useLocale } from "@/components/providers";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { isLocale, type Locale } from "@/lib/numbers";

const LANGUAGES: Record<Locale, string> = { de: "Deutsch", en: "English", "pt-BR": "Português (prévia)" };

export function LanguageMenu() {
  const { t } = useTranslation();
  const locale = useLocale();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button type="button" size="sm" variant="outline" data-testid="language-menu" aria-label={t("language")}>
          <Flag locale={locale} />
          <ChevronDownIcon aria-hidden="true" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuRadioGroup value={locale} onValueChange={(value) => { if (isLocale(value)) setLanguage(value); }}>
          {Object.entries(LANGUAGES).map(([code, label]) => (
            <DropdownMenuRadioItem key={code} value={code}>
              {isLocale(code) && <Flag locale={code} />}
              {label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
