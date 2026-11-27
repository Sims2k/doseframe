import type { Locale } from "@/lib/numbers";

export function Flag({ locale }: { locale: Locale }) {
  const artwork = {
    de: <>
      <path fill="#181818" d="M0 0h30v6H0z" />
      <path fill="#d00" d="M0 6h30v6H0z" />
      <path fill="#ffce00" d="M0 12h30v6H0z" />
    </>,
    en: <>
      <path fill="#012169" d="M0 0h30v18H0z" />
      <path stroke="#fff" strokeWidth="4" d="m0 0 30 18m0-18L0 18" />
      <path stroke="#c8102e" strokeWidth="1.5" d="m0 0 30 18m0-18L0 18" />
      <path stroke="#fff" strokeWidth="6" d="M15 0v18M0 9h30" />
      <path stroke="#c8102e" strokeWidth="3" d="M15 0v18M0 9h30" />
    </>,
    "pt-BR": <>
      <path fill="#009739" d="M0 0h30v18H0z" />
      <path fill="#fedd00" d="m15 2 12 7-12 7L3 9z" />
      <circle cx="15" cy="9" r="4.2" fill="#002776" />
      <path fill="none" stroke="#fff" strokeWidth="0.9" d="M11 8.3q4-1 7.6 2.6" />
    </>,
  };
  return <svg aria-hidden="true" viewBox="0 0 30 18" className="h-3.5 w-6 shrink-0 overflow-hidden rounded-[2px]">{artwork[locale]}</svg>;
}
