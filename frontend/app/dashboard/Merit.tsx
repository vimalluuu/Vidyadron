import { useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { useText, LocalDate } from "../Locale";
import { grades } from "../exams/catalog";
import type { Exam } from "./Academics";

const base = "/api/v1/exams";
export type Rules = {
  programme:string; minimum:number; accuracy:number; rank_limit:number|null;
  grades:string[]; papers:number; seats:number; review:boolean; final:boolean;
};
type Ranked = {
  grade:string|null; papers?:number;
  user_id:number; rank:number; full_name:string; score:number; nominated:boolean;
  decision?:string; percent:number; accuracy:number|null; missing?:string[];
};
type Board = {
  total:number; rank:number|null; previous:number|null;
  rows:{rank:number; score:number; mine:boolean}[];
  personal:Pick<Ranked,"decision"|"percent"|"accuracy"|"missing"> & {papers?:number};
  rules:Rules|null;
};

export function Criteria({rules:r}:{rules:Rules}) {
  const tr=useText();
  return <div className="space-y-1 text-sm">
    <h4 className="text-base font-bold">{r.programme}</h4>
    <p>{tr("Minimum score")} {r.minimum}% · {tr("Completed exams")} ≥ {r.papers} · {tr("Seats")} {r.seats}</p>
    {r.accuracy>0 && <p>{tr("Minimum accuracy")} {r.accuracy}%</p>}
    {r.rank_limit && <p>{tr("Overall rank")} ≤ {r.rank_limit}</p>}
    <p>{tr("Eligible classes")} · {r.grades.length?r.grades.map(g=>tr(g)).join(", "):tr("All classes")}</p>
    <p className="sub">{tr(r.final?"Selection finalised":"Live standings may change until the list is finalised.")}</p>
  </div>;
}

function Selection({exam,rows}:{exam:Exam;rows:Ranked[]}) {
  const tr=useText();
  const cache=useQueryClient();
  const rules=exam.selection;
  const [changed,setChanged]=useState(false);
  const chosen=rows.filter(r=>r.decision==="Selected" || r.decision==="Shortlisted");
  const save=useMutation({
    mutationFn:(body:FormData|null|"approve")=>{
      const approve=body==="approve";
      const data=approve?chosen.map(r=>r.user_id):body && {
        programme:body.get("programme"), minimum:Number(body.get("minimum")), accuracy:Number(body.get("accuracy")),
        rank_limit:Number(body.get("rank_limit"))||null, grades:body.getAll("grades"),
        papers:Number(body.get("papers")),seats:Number(body.get("seats")),review:body.has("review"),
      };
      return api(base+"/"+exam.id+"/selection"+(approve?"/approve":"")+"?revision="+exam.revision,
        {method:approve?"POST":"PUT",body:JSON.stringify(data)});
    },
    onSuccess:()=>cache.invalidateQueries({queryKey:["exams"]}),
  });
  return <div className="my-4 space-y-3 rounded-xl bg-blue-50 p-4">
    {rules && <Criteria rules={rules}/>}
    {!rules?.final && (rules || !exam.archived) && <>
      <p>{tr("Eligible students fill seats in rank order. The remaining eligible students are waitlisted.")}</p>
      <p className="font-semibold">{!rules?tr("Save criteria to enable automatic selection."):rules.review?
        tr("Students are shortlisted until you approve the list."):tr("Students are selected automatically as results change.")}</p>
    </>}
    {!rules?.final && !exam.archived && <details>
      <summary className="cursor-pointer font-bold text-blue-800">{tr("Set eligibility and selection")}</summary>
      <form className="mt-3 grid gap-3" onChange={()=>setChanged(true)} onSubmit={e=>{e.preventDefault();save.mutate(new FormData(e.currentTarget));}}>
        <label>{tr("Programme name")}<input name="programme" className="field" required maxLength={100} defaultValue={rules?.programme}/></label>
        <div className="grid grid-cols-2 gap-3">
          <label>{tr("Minimum score")} (%)<input className="field" type="number" name="minimum" min={0} max={100} step=".01" required defaultValue={rules?.minimum}/></label>
          {exam.mode==="ONLINE" && <label>{tr("Minimum accuracy")} (%)<input className="field" type="number" name="accuracy" min={0} max={100} step=".01" required defaultValue={rules?.accuracy??0}/></label>}
          <label>{tr("Maximum rank (optional)")}<input className="field" type="number" name="rank_limit" min={1} max={1000000} defaultValue={rules?.rank_limit??""}/></label>
          <label>{tr("Completed exams")}<input className="field" type="number" name="papers" min={1} max={10000} required defaultValue={rules?.papers??1}/></label>
          <label>{tr("Seats")}<input className="field" type="number" name="seats" min={1} max={10000} required defaultValue={rules?.seats}/></label>
        </div>
        <fieldset><legend>{tr("Eligible classes")} · {tr("Leave empty for all classes")}</legend>
          <div className="mt-2 flex flex-wrap gap-3">{grades.map(g=><label key={g}><input type="checkbox" name="grades" value={g} defaultChecked={rules?.grades.includes(g)}/> {tr(g)}</label>)}</div>
        </fieldset>
        <label><input type="checkbox" name="review" defaultChecked={rules?.review??true}/> {tr("Require approval before selection")}</label>
        <p>{tr("The best attempt counts. Ties use fewer wrong answers, then earlier submission, then account ID.")}</p>
        <button className="btn" disabled={save.isPending}>{tr("Save criteria")}</button>
        {rules && <button type="button" className="more" disabled={save.isPending} onClick={()=>{if(confirm(tr("Remove the rules and live shortlist?")))save.mutate(null);}}>{tr("Disable selection")}</button>}
      </form>
    </details>}
    {rules && <p className="font-bold">{tr("Qualifying places")} · {chosen.length} / {rules.seats}</p>}
    {!!chosen.length && rules && !rules.final && <button className="btn" disabled={changed || save.isPending}
      onClick={()=>{if(confirm(tr("Finalise all selected or shortlisted students, regardless of filters? Later results will not change this list."))) save.mutate("approve");}}>
      {tr("Approve and finalise list")}</button>}
    {changed && <p role="status">{tr("Save criteria before approval.")}</p>}
    {save.error && <p role="alert" className="text-red-700">{tr(save.error.message)}</p>}
  </div>;
}

export function MeritList({exam,enabled=true}:{exam:Exam;enabled?:boolean}) {
  const tr=useText();
  const [filter,setFilter]=useState("");
  const ranking = useQuery({
    queryKey: ["exams", exam.id, "ranks"], enabled,
    queryFn: () => api<Ranked[]>(`${base}/${exam.id}/rankings`),
  });
  const nominate = useMutation({
    mutationFn: (row: Ranked) => api(`${base}/${exam.id}/scholars/${row.user_id}?nominated=${!row.nominated}`, {method:"PUT"}),
    onSuccess: () => ranking.refetch(),
  });
  const rows=ranking.data ?? [];
  const decisions=Array.from(new Set(rows.map(row=>row.decision)));
  const current=decisions.includes(filter)?filter:"";
  return <div className="space-y-3 text-sm">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className="text-lg font-bold">{tr("Student rankings")} {ranking.data && "· "+rows.length}</h3>
      <button className="more" disabled={ranking.isFetching} onClick={()=>ranking.refetch()}>{tr("Refresh rankings")}</button>
    </div>
    {ranking.isLoading && <p role="status">{tr("Loading results…")}</p>}
    {ranking.error && <p role="alert">{tr(ranking.error.message)}</p>}
    {ranking.data && !ranking.error && <>
      <Selection exam={exam} rows={rows}/>
      {!rows.length && <p className="sub">{tr("Rankings appear after a student submits this exam or you import offline marks.")}</p>}
      {exam.selection && rows.length>0 && <select className="field sm:max-w-xs" value={current} onChange={e=>setFilter(e.target.value)} aria-label={tr("Selection status")}>
        <option value="">{tr("All decisions")} ({rows.length})</option>
        {decisions.map(s=>s && <option key={s} value={s}>{tr(s)} ({rows.filter(r=>r.decision===s).length})</option>)}
      </select>}
      <ol className="space-y-2">{rows.filter(r=>!current || current===r.decision).map(row=>
        <li key={row.user_id} className="flex flex-wrap items-center gap-3 rounded-xl bg-slate-50 p-4">
          <b className="rounded-lg bg-blue-100 px-3 py-2 text-blue-900">#{row.rank}</b>
          <div className="min-w-0 flex-1 basis-48 break-words">
            <strong className="text-base">{row.full_name}</strong>
            <p>{row.score} / {exam.total_marks} ({row.percent}%){row.accuracy!=null && " · "+tr("Accuracy")+" "+row.accuracy+"%"}</p>
            <p className="sub">{row.grade && tr("Class")+" "+tr(row.grade)}{row.papers!=null && (row.grade?" · ":"")+tr("Completed exams")+" "+row.papers}</p>
          </div>
          {row.decision && <div>
            <b className="text-blue-800">{tr(row.decision)}</b>
            {!exam.selection?.final && !!row.missing?.length && <p className="sub">{tr("Still needed")} · {row.missing.map(k=>tr(k)).join(", ")}</p>}
          </div>}
          {(!exam.selection || row.nominated) && <button className="more" disabled={nominate.isPending} onClick={()=>nominate.mutate(row)}>{tr(row.nominated?"Withdraw nomination":"Nominate scholar")}</button>}
        </li>)}</ol>
    </>}
    {nominate.error && <p role="alert" className="text-red-700">{tr(nominate.error.message)}</p>}
  </div>;
}

export function Leaderboard({userId,admin}:{userId:number;admin:boolean}) {
  const tr=useText();
  const params=useSearchParams();
  const [paper,select]=useState(params.get("paper")??"");
  const exams=useQuery({queryKey:["exams",userId],queryFn:()=>api<Exam[]>(base)});
  const papers=exams.data?.filter(e=>admin ? e.is_published : e.my_attempt?.rank)??[];
  const exam=papers.find(e=>String(e.id)===paper)??papers.find(e=>!e.archived)??papers[0];
  return <section className="space-y-5">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <h2 className="text-2xl font-extrabold">{tr("Leaderboard")}</h2>
      {exam && <label className="min-w-0 font-semibold">{tr("Paper")}<select value={exam.id} className="field sm:max-w-sm" onChange={e=>select(e.target.value)}>
        {papers.map(e=><option key={e.id} value={e.id}>{e.title} · #{e.id}{e.archived && " · "+tr("Archived")}</option>)}
      </select></label>}
    </div>
    {exams.isPending?<p role="status">{tr("Loading results…")}</p>:exams.error?<p role="alert">{tr(exams.error.message)}</p>:exam?
      admin?<div className="panel"><MeritList key={exam.id+"-"+exam.revision} exam={exam}/></div>:
      <Standings key={exam.id} exam={exam} credits={papers.length} userId={userId}/>:
      <div className="panel space-y-4"><p>{admin?tr("Publish a paper in Academics to set selection criteria and view rankings."):tr("Complete the exam to view the leaderboard.")}</p>
        <Link className="btn" href="/dashboard">{tr(admin?"Academics":"Available exams")}</Link></div>}
  </section>;
}

function Standings({exam,credits,userId}:{exam:Exam;credits:number;userId:number}) {
  const tr=useText();
  const [scope,setScope]=useState("overall");
  const [period,setPeriod]=useState("all");
  const query=useQuery({
    queryKey:["exams","board",userId,exam.id,scope,period],
    queryFn:()=>api<Board>(base+"/"+exam.id+"/leaderboard?scope="+scope+"&period="+period),
    refetchInterval:60000,
  });
  const board=query.data, me=board?.personal;
  const change=board?.previous && board.rank ? board.previous-board.rank : 0;
  const best=exam.my_attempt!.best_score;
  const higher=board?.rows.find(r=>r.rank===(board.rank??0)-1);
  const own=board?.rows.find(r=>r.mine);
  const history=exam.history.slice(0,10).reverse();
  return <div className="grid items-start gap-5 lg:grid-cols-[1.5fr_1fr]">
    <section className="panel min-w-0 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">{[["overall","Overall"],["grade","My class"],["school","My school"],["state","My state"]].map(([key,title])=>
          <button key={key} aria-pressed={scope===key} className={scope===key?"btn":"btn-outline"} onClick={()=>setScope(key)}>{tr(title)}</button>)}</div>
        <select className="field sm:max-w-52" aria-label={tr("Challenge period")} value={period} onChange={e=>setPeriod(e.target.value)}>
          <option value="all">{tr("All time")}</option><option value="week">{tr("Weekly challenge")}</option><option value="month">{tr("Monthly challenge")}</option>
        </select>
      </div>
      {query.isPending && <p role="status">{tr("Loading results…")}</p>}
      {query.error && <p role="alert">{tr(query.error.message)} <button className="more" onClick={()=>query.refetch()}>{tr("Retry")}</button></p>}
      {board && <>
        <div className="rounded-2xl bg-[#10274e] p-5 text-white" aria-live="polite">
          <p className="font-semibold text-blue-100">{tr("Your rank")}</p>
          <div className="my-2 flex flex-wrap items-center gap-4">
            <strong className="text-3xl">{board.rank?"#"+board.rank+" / "+board.total:"—"}</strong>
            {board.previous && board.rank && <span>{change>0?"↑ "+change:change<0?"↓ "+Math.abs(change):"="} · {tr("Previous rank")} #{board.previous}</span>}
          </div>
          <p className="text-sm">{!board.rank?tr("No result in this group or period."):higher && own?
            tr("Gap to the next rank")+" · "+Number((higher.score-own.score).toFixed(2))+" "+tr(higher.score-own.score===1?"mark":"marks"):tr("You lead this group!")}</p>
        </div>
        <ol className="space-y-2">{board.rows.map(r=><li key={r.rank} className={"flex items-center gap-3 rounded-xl px-4 py-3 "+(r.mine?"bg-blue-100 font-bold text-blue-900":"bg-slate-50")}>
          <span className={"grid h-9 w-11 place-items-center rounded-lg font-bold "+(["","bg-amber-200 text-amber-950","bg-slate-200 text-slate-900","bg-orange-200 text-orange-950"][r.rank]??"")}>#{r.rank}</span><span className="flex-1">{tr(r.mine?"You":"Participant")}</span>
          <span className="tabular-nums">{r.score} / {exam.total_marks}</span>
        </li>)}</ol>
        <p className="sub text-sm">{tr("Top ten and your neighbours. Challenges reset on Monday or the first day of the month, India time.")}</p>
        <p className="sub text-sm">{tr("The best attempt counts. Ties use fewer wrong answers, then earlier submission, then account ID.")}</p>
      </>}
    </section>
    <div className="grid min-w-0 gap-5">
      {board?.rules && me && <section className="panel space-y-3 border-blue-200">
        <p className="kicker">{tr("Selection status")}</p>
        <h3 className="text-xl font-bold text-blue-800">{tr(me.decision)}</h3>
        <Criteria rules={board.rules}/>
        {!board.rules.final && !!me.missing?.length && <p className="text-sm">{tr("Still needed")} · {me.missing.map(k=>tr(k)).join(", ")}</p>}
      </section>}
      <section className="panel space-y-4">
        <h3 className="section-title">{tr("Personal best")}</h3>
        <p className="text-2xl font-extrabold">{best} / {exam.total_marks} <span className="text-base text-blue-700">{me && me.percent+"%"}</span></p>
        {me && me.accuracy!==null && <p>{tr("Accuracy")} · {me.accuracy}%</p>}
        <div className="flex flex-wrap gap-2 text-sm font-semibold">
          <span className="rounded-full bg-blue-50 px-3 py-2">{credits} {tr("participation")} {tr(credits===1?"credit":"credits")}</span>
          {exam.my_attempt!.rank!<=3 && <span className="rounded-full bg-amber-100 px-3 py-2">{tr("Top three")}</span>}
          {best===exam.total_marks && <span className="rounded-full bg-emerald-100 px-3 py-2">{tr("Perfect score")}</span>}
          {history.length>1 && history.at(-1)!.score>history[0].score && <span className="rounded-full bg-emerald-100 px-3 py-2">{tr("Improving")}</span>}
        </div>
        <h4 className="font-semibold">{tr("Recent attempts")}</h4>
        {history.map(h=><Link key={h.id} className="grid gap-1 text-sm" href={"/exam/"+h.id}>
          <span className="flex flex-wrap justify-between gap-2"><LocalDate value={h.submitted_at} time/><strong>{h.score}</strong></span>
          <span className="h-2 overflow-hidden rounded-full bg-slate-100"><span className="block h-full rounded-full bg-blue-600" style={{width:Math.min(100,h.score/exam.total_marks*100)+"%"}}/></span>
        </Link>)}
      </section>
    </div>
  </div>;
}
