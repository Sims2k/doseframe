"use client";

import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import de from "@/locales/de.json";
import en from "@/locales/en.json";
import ptBR from "@/locales/pt-BR.json";

// Interface text only. Protocol content is shown as approved, and units are never translated.
void i18n.use(initReactI18next).init({
  resources: { en: { translation: en }, de: { translation: de }, "pt-BR": { translation: ptBR } },
  lng: "de",
  fallbackLng: "en",
  interpolation: { escapeValue: false },
  returnNull: false,
});

export default i18n;
