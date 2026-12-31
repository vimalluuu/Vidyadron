"use client";
import { LocalDate, useLanguage, useText } from "@/app/Locale";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, ApiError, API_URL } from "../api";
import { Icon } from "../Icons";
import ExamEditor, { type Question } from "./ExamEditor";
import { Criteria, MeritList, type Rules } from "./Merit";
import SharingControl from "./SharingControl";

const base = "/api/v1/exams";
type User = { id: number; role: string; full_name: string };
export type Exam = {
  archived:boolean; revision:number; selection:Rules|null;
  email_admit:boolean; schedule:string; negative_marking:number; show_solutions:boolean;
  history:{id:number;score:number;submitted_at:string}[];
  id: number; title: string; subject: string; grade: string; mode: "ONLINE" | "OFFLINE";
  duration_mins: number; total_marks: number; proctoring_enabled: boolean; is_published: boolean;
  roll: string | null; registrations: number; active_id: number | null;
  my_attempt: { decision?:string; id: number; status: string; score: number; rank: number | null; best_score: number; school_rank?:number; state_rank?:number; nominated?:boolean } | null;
};
type School = { name: string; code: number; share_results:boolean };

function SchoolLink({ user }: { user: User }) {
  const tr = useText();
  const cache = useQueryClient();
  const current = useQuery({ queryKey: ["school", user.id], queryFn: () => api<School | null>(base + "/school") });
  const lookup = useMutation({ mutationFn: (code: string) => api<School>(base + "/school?code=" + encodeURIComponent(code)) });
  async function refresh() {
    lookup.reset();
    await Promise.all(["school","exams","sports-entries"].map(key => cache.invalidateQueries({ queryKey: [key] })));
  }
  const error = current.error || lookup.error;
  return <details className="panel text-sm">
    <summary className="cursor-pointer font-bold">{tr(current.data?.name ?? "Connect your school")}</summary>
    {current.data ? <div className="mt-4 flex flex-wrap items-center gap-4">
      <SharingControl checked={current.data.share_results} refresh={()=>current.refetch()}
        path={base+"/school/results?code="+current.data.code+"&enabled="+!current.data.share_results}
        label={tr("Share my best marks and school rank for exams this school registered me for. Under 18s need guardian approval.")} />
      <p>{tr("Disconnect to stop sharing your information with this school.")}</p>
      <SharingControl path={base+"/school/0"} label={tr("Disconnect school")} refresh={refresh} />
    </div> : <>
      <form className="mt-4 flex flex-wrap items-end gap-3" onSubmit={event => {
        event.preventDefault();
        lookup.mutate(String(new FormData(event.currentTarget).get("code")));
      }}>
        <label className="grid gap-1 font-semibold">{tr("Code from your school")}
          <input required name="code" inputMode="numeric" pattern="[1-9][0-9]{0,9}" className="field" disabled={lookup.isPending} onChange={() => lookup.reset()} />
        </label>
        <button className="btn-outline" disabled={lookup.isPending}>{tr("Find school")}</button>
      </form>
      {lookup.data && <div className="mt-4 space-y-3">
        <p className="sub">{tr("Connecting lets")} <b>{lookup.data.name}</b> {tr("see your name, register you for exams and sports, and print your admit cards and passes. If you’re under 18, ask your parent or guardian first.")}</p>
        <SharingControl path={base+"/school/"+lookup.data.code} label={tr("Connect to ")+lookup.data.name} refresh={refresh} />
      </div>}
    </>}
    {error && <p className="mt-3 text-red-700" role="alert">{tr(error.message)}</p>}
  </details>;
}

function Upload({ exam, marks = false }: { exam: Exam; marks?: boolean }) {
  const tr = useText();
  const cache = useQueryClient();
  const action = marks ? "offline-marks" : "register";
  const send = useMutation({
    mutationFn: (body: FormData) => api<{ imported: number; updated: number; added: number }>(
      `${base}/${exam.id}/${action}`, { method: "POST", body }
    ),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["exams"] }),
  });
  return <details className="border-t py-3 text-sm">
    <summary className="cursor-pointer font-bold">{tr(marks ? "Import offline marks" : "Register students by CSV or Excel")}</summary>
    <p className="sub mt-3">{tr("Upload a CSV or XLSX with up to 1,000 rows with the header")} <code>{marks ? "email,score,wrong_count" : "email"}</code>. {tr(marks ? "Matching results will be updated." : "Use registered student emails.")}</p>
    <form className="mt-3 flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); send.mutate(new FormData(e.currentTarget)); }}>
      <input name="file" type="file" accept=".csv,.xlsx,text/csv" className="field" required aria-label={tr(marks ? "Marks sheet" : "Student list")} onChange={() => send.reset()} />
      <button className="btn" disabled={send.isPending}>{tr(marks ? "Publish marks" : "Register students")}</button>
    </form>
    {send.data && <p role="status" className="mt-3 text-emerald-700">{marks ? send.data.imported+" "+tr("new results,")+" "+send.data.updated+" "+tr("updated.") : send.data.added+" "+tr("new registrations. Existing registrations were kept.")}</p>}
    {send.error && <ExamError error={send.error} id={exam.id} />}
  </details>;
}

function ExamError({ error, id }: { error: Error; id: number }) {
  const tr = useText();
  return <p className="mt-3 text-sm text-red-700" role="alert">{tr(error.message)} {error instanceof ApiError && error.status === 402 &&
    <Link className="more" href={`/store#exam-${id}`}>{tr("View in store")}</Link>}</p>;
}

function PreviewPaper({exam,questions}:{exam:Exam;questions:Question[]}){
  const lang=useLanguage();
  const tr=useText();
  const [score,setScore]=useState<number>();
  return <details className="my-3 rounded-xl bg-slate-50 p-3">
    <summary className="cursor-pointer font-bold">{tr("Preview paper")}</summary>
    <p className="sub my-3">{tr("Practice preview only. No attempt or rank is recorded.")}</p>
    <form className="grid gap-4" onChange={()=>setScore(undefined)} onSubmit={e=>{
      e.preventDefault();
      const data=new FormData(e.currentTarget);
      const total=questions.reduce((sum,q,i)=>sum+(data.has(String(i))?
        Number(data.get(String(i)))===q.correct_index?q.marks:-exam.negative_marking:0),0);
      setScore(Math.max(0,Number(total.toFixed(2))));
    }}>
      {questions.map((q,i)=>{
        const text=q.translations?.[lang]??q;
        return <fieldset key={i} className="grid gap-2"><legend className="mb-2 font-bold">{i+1}. {text.prompt}</legend>
          {text.options.map((o,j)=><label key={j}><input type="radio" name={String(i)} value={j}/> {o}</label>)}
        </fieldset>;
      })}
      <button className="btn">{tr("Check answers")}</button>
      {score!==undefined && <p role="status" className="font-bold">{score} / {exam.total_marks}</p>}
    </form>
  </details>;
}

function AdminPreview({ exam }: { exam: Exam }) {
  const tr = useText();
  const [questions, setQuestions] = useState(false);
  const [ranks, setRanks] = useState(false);
  const bank = useQuery({
    queryKey: ["exams", exam.id, "bank"], enabled: questions,
    queryFn: () => api<Question[]>(`${base}/${exam.id}/questions`),
  });
  return <div className="text-sm">
    <details className="border-t py-3" onToggle={event => setQuestions(event.currentTarget.open)}>
      <summary className="cursor-pointer font-bold">{tr("Question bank")}</summary>
      {bank.isLoading && <p>{tr("Loading questions…")}</p>}
      {bank.error && <p role="alert">{tr(bank.error.message)}</p>}
      {bank.data?.length===0 && <p>{tr("No questions on this paper.")}</p>}
      {!!bank.data?.length && <PreviewPaper key={exam.revision} exam={exam} questions={bank.data}/>}
      {bank.data?.map((row, index) => <div className="mt-4" key={index}>
        <p className="sub">{row.section} · {row.marks} {tr("marks")}</p>
        <p className="my-1 font-semibold">{index + 1}. {row.prompt}</p>
        <ul>{row.options.map((option, id) => <li key={id} className={row.correct_index === id ? "font-bold text-emerald-700" : ""}>
          {String.fromCharCode(65 + id)}. {option} {row.correct_index === id && tr(" (correct)")}</li>)}</ul>
        {row.explanation && <p className="mt-1">{row.explanation}</p>}
        {row.source && <p className="sub">{tr("Source ·")} {row.source}</p>}
      </div>)}
    </details>
    {exam.is_published && <details className="border-t py-3" onToggle={event => setRanks(event.currentTarget.open)}>
      <summary className="cursor-pointer font-bold">{tr("Merit list")}</summary>
      <MeritList key={exam.revision} exam={exam} enabled={ranks}/>
    </details>}
  </div>;
}

function SchoolResults({url}: {url:string}) {
  const tr = useText();
  const [open,setOpen] = useState(false);
  const results = useQuery({
    queryKey:["exams",url,"school-results"], enabled:open,
    queryFn:()=>api<{roll:string;full_name:string;score:number;school_rank:number}[]>(url+"/rankings"),
  });
  return <details className="border-t py-3 text-sm" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary className="cursor-pointer font-bold">{tr("Shared school results")}</summary>
    <p className="sub my-2">{tr("Only students registered by your school who opted in appear here.")}</p>
    {results.isFetching ? <p>{tr("Loading results…")}</p> : results.error ? <p role="alert">{tr(results.error.message)}</p> :
      !results.data?.length ? <p>{tr("No shared results yet.")}</p> :
      results.data.map(r=><p key={r.roll} className="mt-2">#{r.school_rank} · {r.full_name} · {r.roll} · <b>{r.score} {tr("marks")}</b></p>)}
  </details>;
}

function ExamCard({ exam, user, dirty }: { exam: Exam; user: User; dirty:boolean }) {
  const lang = useLanguage();
  const tr = useText();
  const router = useRouter();
  const cache = useQueryClient();
  const student = user.role === "STUDENT";
  const admin = user.role === "ADMIN";
  const result = exam.my_attempt?.rank ? exam.my_attempt : null;
  const url = `${base}/${exam.id}`;
  const send = useMutation({mutationFn:()=>api(url+"/email-admit",{method:"POST"})});
  const action = useMutation({
    mutationFn: (name: "register" | "start" | "publish" | "archive" | "delete" | "copy") =>
      api<{ id: number }>(url + (name==="delete"?"":"/"+name) + (admin?"?revision="+exam.revision:""), { method: name==="delete"?"DELETE":"POST" }),
    onSuccess: (data, name) => {
      cache.invalidateQueries({ queryKey: ["exams"] });
      if (name === "start") router.push(`/exam/${data.id}`);
    },
  });
  return <article className="panel flex flex-col break-words" id={`exam-${exam.id}`}>
    <div className="flex items-center justify-between gap-3">
      <p className="kicker">{exam.subject} · {tr(/^[0-9]+$/.test(exam.grade) ? "Class " : "")}{tr(exam.grade)}</p>
      <span className="rounded-lg bg-blue-50 px-3 py-1 text-xs font-bold text-blue-800">{tr(exam.archived ? "Archived" : exam.is_published ? exam.mode === "ONLINE" ? "Online" : "Offline" : "Draft")}</span>
    </div>
    <h3 className="mt-3 text-xl font-extrabold">{exam.title}</h3>
    <p className="sub mt-2 flex items-center gap-2 text-sm"><Icon name="clock" size={16} /> {exam.duration_mins} {tr("min ·")} {exam.total_marks} {tr("marks")} {exam.proctoring_enabled && tr("· Proctored")}</p>
    {exam.schedule && <p className="mt-2 text-sm font-semibold">{exam.schedule}</p>}
    {exam.show_solutions && exam.mode === "ONLINE" && <p className="mt-2 text-sm text-blue-800">{tr("Includes solutions after submission")}</p>}
    {student && exam.selection && <details className="mt-4 rounded-xl bg-blue-50 p-4 text-sm">
      <summary className="cursor-pointer font-bold text-blue-800">{tr("Eligibility criteria")}</summary>
      <Criteria rules={exam.selection}/>
    </details>}
    {student && result && <div className="mt-4 rounded-xl bg-emerald-50 p-4 text-sm text-emerald-900">
      <p className="font-bold">{tr("Latest score")} {result.score} / {exam.total_marks}</p>
      <p className="mt-1">{tr("Best score")} {result.best_score} {tr("· Overall rank #")}{result.rank}
        {result.state_rank && tr(" · State #")+result.state_rank}{result.school_rank && tr(" · School #")+result.school_rank}</p>
      {result.decision && <p className="mt-2 font-bold">{exam.selection?.programme} · {tr(result.decision)} · {tr(exam.selection?.final?"Selection finalised":"Provisional")}</p>}
      {result.nominated && <p className="mt-2 font-bold">{tr("Nominated for scholar review")}</p>}
      <div className="mt-3 flex flex-wrap gap-4">
        <Link className="more" href={`/dashboard?tab=leaderboard&paper=${exam.id}`}>{tr("Leaderboard")} →</Link>
        <Link href={`/exam/${result.id}`} className="more">{tr("Score report")}</Link>
        <a className="more" href={`${API_URL}${base}/attempts/${result.id}/certificate?lang=${lang}`}><Icon name="download" size={16} /> {tr("Certificate")}</a>
      </div>
    </div>}
    {student && exam.history.length > 1 && <details className="mt-4 text-sm">
      <summary className="cursor-pointer font-bold">{tr("All attempts (")}{exam.history.length})</summary>
      {exam.history.map(h=><Link key={h.id} className="mt-2 block text-blue-800 underline" href={"/exam/"+h.id}>
        <LocalDate value={h.submitted_at} time /> · {h.score} / {exam.total_marks} {tr("marks")}</Link>)}
    </details>}
    {exam.roll && <p className="mt-4 text-sm font-bold">{tr("Roll number")} {exam.roll}</p>}
    {student && !result && exam.mode === "OFFLINE" && exam.roll && <p className="sub mt-2 text-sm">{tr("Confirm your exam date and venue with your coordinator. Your marks will appear here once published.")}</p>}
    <div className="mt-auto">
      <div className="flex flex-wrap items-center gap-3 pt-5">
        {admin && <>
          {exam.is_published && <button className="more" disabled={action.isPending} onClick={()=>action.mutate("copy")}>{tr("Copy to new draft")}</button>}
          {action.isSuccess && action.variables==="copy" && <p role="status">{tr("Draft created")} #{action.data.id}</p>}
          {(!exam.is_published || exam.archived) && <button className="btn" disabled={dirty || action.isPending} onClick={()=>{
            if(confirm(tr("Publish this saved paper and lock its questions?"))) action.mutate("publish");
          }}>{tr(exam.archived?"Republish":"Publish exam")}</button>}
          {!exam.archived && <button className="btn-outline" disabled={dirty || action.isPending} onClick={()=>{
            if(confirm(tr(exam.is_published?"Stop new entries and keep existing results?":"Permanently delete this unused draft and its questions?"))) action.mutate(exam.is_published?"archive":"delete");
          }}>{tr(exam.is_published?"Withdraw and archive":"Delete draft")}</button>}
        </>}
        {student && (!exam.archived || exam.active_id) && exam.mode === "ONLINE" && (exam.active_id
          ? <Link className="btn" href={`/exam/${exam.active_id}`}>{tr("Resume exam")}</Link>
          : <button className="btn" disabled={action.isPending} onClick={() => action.mutate("start")}>{tr(result ? "Retake exam" : "Start exam")}</button>)}
        {student && !exam.archived && exam.mode === "OFFLINE" && !result && !exam.roll && <button className="btn" disabled={action.isPending} onClick={() => action.mutate("register")}>{tr("Register for exam")}</button>}
        {exam.registrations > 0 && <a className="btn-outline" href={`${API_URL}${url}/admit-cards?lang=${lang}`}><Icon name="download" size={16} /> {student ? tr("Admit card") : tr("Admit cards")+" ("+exam.registrations+")"}</a>}
        {exam.email_admit && exam.registrations > 0 && <button className="more" disabled={send.isPending} onClick={()=>send.mutate()}>{tr("Email me the link")}</button>}
      </div>
      {send.isSuccess && <p role="status" className="mt-2 text-sm">{tr("Check your account email for the sign-in link.")}</p>}
      {send.error && <p role="alert" className="mt-2 text-sm text-red-700">{tr(send.error.message)}</p>}
      {action.error && <ExamError error={action.error} id={exam.id} />}
      {!student && <div className="mt-4">
        {!admin && exam.registrations > 0 && <SchoolResults url={url} />}
        {admin && <AdminPreview exam={exam} />}
        {exam.is_published && !exam.archived && <Upload exam={exam} />}
        {admin && exam.is_published && !exam.archived && exam.mode === "OFFLINE" && <Upload exam={exam} marks />}
      </div>}
    </div>
  </article>;
}

export default function Academics({ user }: { user: User }) {
  const tr = useText();
  const [dirty,setDirty] = useState(false);
  const exams = useQuery({
    queryKey: ["exams", user.id], queryFn: () => api<Exam[]>(base), enabled: user.role !== "COACH_ACADEMY",
  });
  if (user.role === "COACH_ACADEMY") return null;
  const credits = exams.data?.filter(exam => exam.my_attempt?.rank).length;
  return <section id="results" className="grid gap-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="section-title">{tr(user.role === "STUDENT" ? "Exams & results" : "Exam management")}</h2>
      {user.role === "STUDENT" && credits !== undefined && <span className="text-sm font-bold text-blue-800">{credits} {tr("participation")} {tr(credits === 1 ? "credit" : "credits")}</span>}
    </div>
    {user.role === "ADMIN" ? <ExamEditor exams={exams.data ?? []} dirty={dirty} changed={setDirty}/> : user.role === "STUDENT" ? <SchoolLink user={user} /> :
      <div className="panel">
        <h3 className="text-lg font-bold">{tr("School code")} {user.id}</h3>
        <p className="sub mt-2 text-sm">{tr("Ask students to connect with this code in their dashboard before uploading a class list.")}</p>
        <Link className="more mt-3" href="/downloads"><Icon name="download" size={16}/> {tr("School kit & templates")}</Link>
      </div>}
    {exams.isLoading && <p className="sub">{tr("Loading exams…")}</p>}
    {exams.error && <p role="alert" className="text-red-700">{tr(exams.error.message)}</p>}
    {exams.data?.length === 0 && <p className="panel">{tr("No exams are available yet.")}</p>}
    <div className="grid gap-5 lg:grid-cols-2">{exams.data?.map(exam => <ExamCard dirty={dirty} key={exam.id} exam={exam} user={user}/>)}</div>
  </section>;
}
