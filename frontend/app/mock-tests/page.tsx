"use client";
import { useText } from "@/app/Locale";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Icon, Illustration } from "../Icons";
import { questions, score } from "./practice";

export default function Practice() {
  const tr = useText();
  const [end, setEnd] = useState(0);
  const [seconds,setSeconds] = useState(0);
  const [index,setIndex] = useState(0);
  const [answers,setAnswers] = useState<number[]>([]);
  const current = questions[index];
  const finished = end > 0 && !seconds;
  useEffect(() => {
    if (!end || finished) return;
    const timer = setInterval(() => setSeconds(Math.max(0,Math.ceil((end-Date.now())/1000))),250);
    return ()=>clearInterval(timer);
  },[end,finished]);

  function start() {
    setIndex(0);
    setAnswers([]);
    setEnd(Date.now()+300000);
    setSeconds(300);
  }
  return <main className="bg-[#f5f8fd] py-12">
    <div className="wrap max-w-4xl">
      {!end ? <>
        <h1 className="title">{tr("Mock tests")}</h1>
        <p className="sub mt-3">{tr("Try a short practice round or sign in for scored papers and saved results.")}</p>
        <section className="panel mt-8 flex flex-wrap items-center gap-7 sm:p-9">
          <Illustration index={2}/>
          <div className="min-w-0 flex-1 basis-60">
            <p className="kicker">{tr("Free practice")}</p>
            <h2 className="mt-2 text-2xl font-extrabold">{tr("Mixed aptitude test")}</h2>
            <p className="sub mt-2 text-sm">{tr("5 questions · 5 minutes · 1 mark each")}</p>
          </div>
          <button className="btn" onClick={start}>{tr("Start practice")} <Icon name="arrow"/></button>
        </section>
        <p className="sub mt-3 text-sm">{tr("Original practice questions with explanations. This attempt stays in your browser and does not affect rankings.")}</p>
        <div className="mt-9 grid gap-6 sm:grid-cols-2">
          <Link className="panel grid gap-3" href="/dashboard">
            <h2 className="text-xl font-extrabold">{tr("Timed exams")}</h2><p className="sub">{tr("Take a published exam and track your results in your dashboard.")}</p>
            <span className="more justify-start">{tr("View available exams")} <Icon name="arrow"/></span></Link>
          <Link className="panel grid gap-3" href="/store">
            <h2 className="text-xl font-extrabold">{tr("Papers and test packs")}</h2><p className="sub">{tr("Browse the digital store for previous year papers and mock test packs.")}</p>
            <span className="more justify-start">{tr("Visit store")} <Icon name="arrow"/></span></Link>
        </div>
      </> : finished ? <>
        <p className="kicker">{tr("Practice complete")}</p><h1 role="status" className="title mt-3">{tr("Your score is")} {score(answers)} / {questions.length}</h1>
        <div className="my-6 flex flex-wrap gap-3"><button onClick={start} className="btn">{tr("Try again")}</button><Link className="btn-outline" href="/dashboard">{tr("View timed exams")}</Link></div>
        <h2 className="section-title mb-5">{tr("Answer review")}</h2>
        {questions.map((q,i)=><article key={i} className="panel mb-4">
          <h3 className="font-bold">{i+1}. {tr(q.prompt)}</h3>
          <p className={"mt-3 font-bold "+(q.answer===answers[i]?"text-emerald-700":"text-orange-800")}>{tr(q.answer===answers[i]?"Correct":answers[i]===undefined?"Skipped":"Incorrect")} · {tr(q.choices[answers[i]] || "No answer")}</p>
          <p className="sub mt-2"><strong>{tr(q.choices[q.answer])}</strong> — {tr(q.explanation)}</p>
        </article>)}
      </> : <section className="panel sm:p-10">
        <div className="flex justify-between gap-2"><p className="font-bold">{tr("Question")} {index+1} {tr("of")} {questions.length}</p>
          <div role="timer" className="flex items-center gap-2 font-bold tabular-nums text-blue-700"><Icon name="clock"/>{Math.floor(seconds/60)}:{String(seconds%60).padStart(2,"0")}</div>
        </div>
        <fieldset key={index} className="mt-7 grid gap-3">
          <legend className="mb-5 text-xl font-bold">{tr(current.prompt)}</legend>
          {current.choices.map((v,i)=><label key={i} className={"flex cursor-pointer items-center gap-3 rounded-xl border p-4 font-semibold "+(answers[index]===i?"border-blue-600 bg-blue-50":"hover:bg-slate-50")}>
            <input type="radio" name="option" checked={answers[index]===i} onChange={()=>{
              if(Date.now()>=end) return setSeconds(0);
              const copy=[...answers]; copy[index]=i; setAnswers(copy);
            }}/>{tr(v)}
          </label>)}
        </fieldset>
        <div className="mt-7 flex justify-between gap-3">
          <button disabled={!index} className="btn-outline" onClick={()=>setIndex(index-1)}>{tr("Previous")}</button>
          {index+1===questions.length ? <button className="btn" onClick={()=>setSeconds(0)}>{tr("Submit test")}</button> : <button className="btn" onClick={()=>setIndex(index+1)}>{tr("Next")} <Icon name="arrow" size={16}/></button>}
        </div>
      </section>}
    </div>
  </main>;
}
