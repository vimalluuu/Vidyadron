"use client";
import { useLanguage, useText } from "@/app/Locale";

import Link from "next/link";
import { Icon, Illustration } from "../Icons";
import { classRange, type ExamGuide } from "./catalog";

import { labels, localRange, study } from "./languages";


export default function Card({exam}: { exam: ExamGuide }) {
  const tr = useText();
  const lang = useLanguage();
  return <Link className="panel group flex flex-col gap-4 transition hover:-translate-y-1 hover:border-blue-300" href={"/exams/" + exam.slug + (lang==="en"?"":"?lang="+lang)}>
    <div className="flex items-center gap-4">
      <Illustration index={exam.category} />
      <div><p className="text-xs font-bold text-blue-700">{labels[lang].groups[exam.category]}</p>
        <h3 className="mt-1 text-xl font-extrabold group-hover:text-blue-700">{tr(exam.title)}</h3></div>
    </div>
    <p className="sub mb-2 text-sm">{lang==='en'?exam.name:study[exam.slug][lang==='mr'?0:1]}</p>
    <div className="mt-auto flex items-center justify-between border-t border-slate-100 pt-4 text-sm font-bold">{lang==='en'?classRange(exam):localRange(exam.levels,lang)}<span className="text-blue-700"><Icon name="arrow" /></span></div>
  </Link>;
}
