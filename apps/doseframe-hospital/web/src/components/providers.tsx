"use client";

import { createContext, type ReactNode, useContext, useEffect, useMemo, useState } from "react";
import { I18nextProvider, useTranslation } from "react-i18next";
import { SessionProvider } from "@/components/session";
import { Toaster } from "@/components/ui/sonner";
import type { CalculationOk, Quantity } from "@/lib/api";
import i18n from "@/lib/i18n";
import { isLocale, type Locale } from "@/lib/numbers";

/** The confirmed protocol version, the weight it was chosen for, and which panel follows. */
export type CaseRoute = { versionId: string; weight: Quantity; workflow: "infusion" | "single_dose" };

/**
 * The current case lives in memory only: never in localStorage, cookies or URLs (P-01). A reload
 * or "New calculation" empties it (UX-06). `calculation` is what the cross-check view shows.
 */
type CaseState = {
  calculation: CalculationOk | null;
  setCalculation: (result: CalculationOk | null) => void;
  route: CaseRoute | null;
  setRoute: (route: CaseRoute | null) => void;
};

const CaseContext = createContext<CaseState | null>(null);

export function useCase(): CaseState {
  const value = useContext(CaseContext);
  if (!value) throw new Error("useCase outside Providers");
  return value;
}

const LANGUAGE_KEY = "doseframe.language"; // an interface preference, not case data

export function useLocale(): Locale {
  const { i18n: instance } = useTranslation();
  return isLocale(instance.language) ? instance.language : "de";
}

export function setLanguage(locale: Locale): void {
  void i18n.changeLanguage(locale);
  try {
    window.localStorage.setItem(LANGUAGE_KEY, locale);
  } catch {
    // storage may be unavailable; the language then resets on reload
  }
}

export function Providers({ children }: { children: ReactNode }) {
  const [calculation, setCalculation] = useState<CalculationOk | null>(null);
  const [route, setRoute] = useState<CaseRoute | null>(null);
  const value = useMemo(() => ({ calculation, setCalculation, route, setRoute }), [calculation, route]);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(LANGUAGE_KEY);
      if (isLocale(saved)) void i18n.changeLanguage(saved);
    } catch {
      // ignore
    }
    const sync = (lng: string) => {
      document.documentElement.lang = lng;
    };
    sync(i18n.language);
    i18n.on("languageChanged", sync);
    return () => i18n.off("languageChanged", sync);
  }, []);

  return (
    <I18nextProvider i18n={i18n}>
      <SessionProvider>
        <CaseContext.Provider value={value}>{children}</CaseContext.Provider>
        <Toaster position="top-center" richColors={false} />
      </SessionProvider>
    </I18nextProvider>
  );
}
