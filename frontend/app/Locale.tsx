"use client";

import { createContext, Suspense, useContext, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { language, languages, type Language } from "./exams/languages";
import messages from "./messages.json";

const Locale = createContext<Language>("en");
const key = "vidyadron-language";
const pairs: Record<string, string[]> = messages;

function LanguageSync({set}: {set: (lang: Language) => void}) {
  const requested = useSearchParams().get("lang");
  useEffect(() => {
    let value = requested;
    try {
      if (requested === null) value = localStorage.getItem(key);
      else localStorage.setItem(key, language(requested));
    } catch { /* Storage may be disabled. */ }
    if (value !== null) set(language(value));
  }, [requested, set]);
  return null;
}

export function LocaleProvider({children}: {children: React.ReactNode}) {
  const [lang, set] = useState<Language>("en");
  useEffect(() => { document.documentElement.lang = lang; }, [lang]);
  return <Locale.Provider value={lang}>
    <Suspense><LanguageSync set={set} /></Suspense>
    {children}
  </Locale.Provider>;
}

export const useLanguage = () => useContext(Locale);

export function useText(edition?: Language) {
  const current = useLanguage();
  const lang = edition ?? current;
  return function tr(value = ""): string {
    if (!value || lang === "en") return value;
    const word = value.trim();
    const pair = Object.hasOwn(pairs, word) && pairs[word];
    if (pair) return value.replace(word, pair[lang === "mr" ? 0 : 1]);
    if (/^Class \d+$/.test(word)) return value.replace("Class", tr("Class"));
    if (word.startsWith("value is not a valid email address")) return tr("Invalid email address");
    if (/^(String should|Input should|Row |Line |Unknown user email:|Invalid marks:|Missing or duplicate student|Invalid cells on row|Use unique column names|Upload at most)/.test(word)) {
      return value.replace(/String should have at (?:least|most)|characters|Input should be (?:greater|less) than or equal to|Row|Line|Unknown user email|Invalid marks|Missing or duplicate student on row|Invalid cells on row|Use unique column names including|Upload at most|rows at a time|score or wrong_count is out of range|correct must be A, B, C or D/g, match => match === word ? match : tr(match));
    }
    if (value.includes(" · ")) return value.split(" · ").map(tr).join(" · ");
    return value;
  };
}

export function Text({children}: {children: string}) {
  const tr = useText();
  return tr(children);
}

export function LocalDate({value, time = false}: {value: string; time?: boolean}) {
  const lang = useLanguage();
  const date = new Date(value);
  if (isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(lang+"-IN", {day:"numeric", month:"short", year:"numeric",
    ...(time ? {hour:"numeric", minute:"2-digit"} : {timeZone:"UTC"}),
  }).format(date);
}

export function LanguagePicker() {
  const lang = useLanguage();
  const tr = useText();
  return <select className="language-picker" aria-label={tr("Language")} value={lang} onChange={e=>{
    const url = new URL(location.href);
    url.searchParams.set("lang", e.target.value);
    window.history.replaceState(null, "", url);
  }}>
    {Object.entries(languages).map(([code, title])=><option key={code} lang={code} value={code}>{title}</option>)}
  </select>;
}
