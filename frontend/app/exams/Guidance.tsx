"use client";


import { useLanguage } from "../Locale";
import { classRange, type ExamGuide } from "./catalog";
import { labels, localRange, study } from "./languages";

export default function Guidance({exam}: {exam:ExamGuide}) {

  const lang=useLanguage();
  const words=labels[lang];
  return <section lang={lang}>
    <h2 className="mt-6 text-xl font-bold">{words.levels}</h2>
    <p className="mt-2 font-bold text-blue-700">{lang==="en"?classRange(exam):localRange(exam.levels,lang)}</p>
    <p className="sub mt-2 text-sm">{words.notice}</p>
    <h2 className="mt-8 text-xl font-bold">{words.start}</h2>
    <p className="sub mt-2">{lang==="en"?exam.focus:study[exam.slug][lang==="mr"?0:1]}</p>
  </section>;
}
