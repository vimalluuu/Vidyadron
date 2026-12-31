"use client";
import { useLanguage, useText } from "@/app/Locale";

import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { attachment, publicationQuery } from "../api";
import { categories, Icon } from "../Icons";
import { exams, grades, matchExam } from "./catalog";
import Card from "./Card";
import { labels, localGrade, study } from "./languages";


export default function Directory() {
  const tr = useText();
  const params = useSearchParams();
  const lang = useLanguage();
  const words = labels[lang];
  const query = params.get("q") ?? "";
  const [keyword, setKeyword] = useState(query);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => {
    const sync = () => {
      window.clearTimeout(timer.current);
      timer.current = undefined;
      setKeyword(new URL(location.href).searchParams.get("q") ?? "");
    };
    window.addEventListener("popstate", sync);
    return () => { window.clearTimeout(timer.current); window.removeEventListener("popstate", sync); };
  }, []);
  useEffect(() => {
    if (timer.current === undefined && query === (new URL(location.href).searchParams.get("q") ?? "")) setKeyword(query);
  }, [query]);
  const grade = params.get("class") ?? "";
  const category = params.get("category") ?? "";
  const feed = useQuery(publicationQuery(lang));
  const notices = (feed.data ?? []).filter(p => p.exam_info && (!category || categories[p.exam_info.category]===category) &&
    matchExam({title:p.title,name:p.exam_info.state,levels:p.exam_info.levels},keyword,grade,p.description+" "+tr(p.exam_info.state)));
  const results = exams.filter(exam => (!category || categories[exam.category] === category) && matchExam(exam, keyword, grade, [tr(exam.title),tr(exam.name),...study[exam.slug]].join(" ")));
  const count = results.length+notices.length;
  function filter(name?: string, value?: string) {
    window.clearTimeout(timer.current);
    timer.current = undefined;
    const url = new URL(location.href);
    const next = url.searchParams;
    if (keyword) next.set("q",keyword); else next.delete("q");
    if (name) value ? next.set(name, value) : next.delete(name);
    else {setKeyword("");next.delete("q");next.delete("class");next.delete("category");}
    window.history.replaceState(null, "", url);
  }
  function search(value: string) {
    setKeyword(value);
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => filter("q",value), 180);
  }
  return <div lang={lang}>
    <div className="flex flex-wrap items-center justify-between gap-4">
      <h1 className="title">{words.title}</h1>
    </div>
    <p className="sub mt-3">{words.intro}</p>
    <div className="mt-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr]">
      <label className="field flex items-center gap-3 sm:col-span-2 lg:col-span-1 focus-within:ring-2 focus-within:ring-blue-500">
        <Icon name="search" /><input className="w-full outline-none" aria-label={tr("Search exams")} type="search" value={keyword} placeholder={words.search} onChange={e => search(e.target.value)} onBlur={e => {if(timer.current !== undefined) filter("q",e.target.value);}} />
      </label>
      <select className="field" aria-label={tr("Preparation class")} value={grade} onChange={e => filter("class",e.target.value)}>
        <option value="">{words.all}</option>{grades.slice(3).map(g => <option key={g} value={g}>{localGrade(g,lang)}</option>)}
      </select>
      <select className="field" aria-label={tr("Category")} value={category} onChange={e => filter("category",e.target.value)}>
        <option value="">{words.category}</option>{categories.slice(0,5).map((c,i) => <option key={c} value={c}>{words.groups[i]}</option>)}
      </select>
    </div>
    <div className="my-6 flex items-center justify-between gap-2"><p role="status" className="font-bold">{count} {lang==="en" ? count===1 ? "result" : "results" : "परीक्षा"}</p>
      {(grade || category || keyword) && <button className="more" onClick={() => filter()}>{words.clear}</button>}</div>
    {feed.error && <p className="mb-4 text-sm" role="alert">{tr("Regional notices unavailable.")} <button className="more" onClick={()=>feed.refetch()}>{tr("Retry")}</button></p>}
    {count ? <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
      {notices.map(p=>p.exam_info && <article key={p.id} className="panel flex flex-col gap-3 break-words">
        <p className="text-xs font-bold text-blue-700">{tr(p.exam_info.state)} · {words.groups[p.exam_info.category]}</p>
        <h3 className="text-xl font-extrabold">{p.title}</h3>
        <p className="sub whitespace-pre-line text-sm">{p.description}</p>
        <p className="text-sm">{p.exam_info.levels.map(g=>localGrade(g,lang)).join(", ")}</p>
        <a className="more mt-auto justify-start border-t pt-3" href={attachment(p)}><Icon name="download"/>
          {tr("Exam notice")} (PDF)</a>
      </article>)}
      {results.map(exam => <Card key={exam.slug} exam={exam} />)}</div>
      : <p className="panel">{words.empty}</p>}
  </div>;
}
