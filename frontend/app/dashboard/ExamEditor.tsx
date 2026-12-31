import { useText } from "@/app/Locale";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { grades } from "../exams/catalog";
import type { Exam } from "./Academics";

const base = "/api/v1/exams";
const answers = ["A", "B", "C", "D"];
export type Question = {
  section: string; prompt: string; options: string[]; correct_index: number; marks: number;
  explanation: string; source: string;
  translations?:Record<string,{prompt:string;options:string[];explanation:string}>;
};

function QuestionPicker({ exams, add }: { exams: Exam[]; add: (rows: Question[]) => void }) {
  const tr = useText();
  const [paper, setPaper] = useState("");
  const bank = useQuery({
    queryKey: ["exams", Number(paper), "bank"], enabled: !!paper,
    queryFn: () => api<Question[]>(base + "/" + paper + "/questions"),
  });
  const upload = useMutation({
    mutationFn: (body: FormData) => api<Question[]>(base + "/questions/import", { method: "POST", body }),
    onSuccess: add,
  });
  return <details className="rounded-xl bg-blue-50 p-4 text-sm">
    <summary className="cursor-pointer font-bold">{tr("Reuse questions or import a spreadsheet")}</summary>
    <p className="sub my-3">{tr("Use original or licensed materials only. Include the paper and year in the source column for previous questions. Import up to 500 rows per paper.")}</p>
    <a className="more" download="questions.csv" href="data:text/csv;charset=utf-8,section,prompt,a,b,c,d,correct,marks,source,explanation%0D%0A">{tr("Download question template")}</a>
    <form className="my-4 flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); upload.mutate(new FormData(e.currentTarget)); }}>
      <label className="grow">{tr("CSV or XLSX · correct choice A, B, C or D")}
        <input type="file" name="file" accept=".csv,.xlsx" required className="field" onChange={() => upload.reset()} />
      </label>
      <button disabled={upload.isPending} className="btn-outline self-end">{tr("Import questions")}</button>
    </form>
    {upload.error && <p role="alert" className="text-red-700">{tr(upload.error.message)}</p>}
    <label>{tr("Copy from another paper")}<select className="field" value={paper} onChange={e => setPaper(e.target.value)}>
      <option value="">{tr("Select a question bank")}</option>
      {exams.filter(e => e.mode === "ONLINE").map(e => <option key={e.id} value={e.id}>{e.title} · {tr(e.grade)} · {e.subject}</option>)}
    </select></label>
    {bank.error && <p role="alert">{tr(bank.error.message)}</p>}
    {bank.data && <form key={paper} onSubmit={e => {
      e.preventDefault();
      add(new FormData(e.currentTarget).getAll("q").map(index => bank.data[Number(index)]));
      e.currentTarget.reset();
    }}>
      <div className="my-3 max-h-64 space-y-2 overflow-auto">
        {bank.data.map((q, i) => <label key={i} className="flex items-start gap-2 break-words">
          <input className="mt-1" type="checkbox" name="q" value={i} /> {q.section} · {q.prompt} {q.source && "("+q.source+")"}
        </label>)}
      </div>
      <button className="btn-outline">{tr("Copy selected")}</button>
    </form>}
  </details>;
}

function PaperForm({ exams, draft, initial, changed }: { exams: Exam[]; draft?: Exam; initial: Question[]; changed: (dirty:boolean)=>void }) {
  const tr = useText();
  const cache = useQueryClient();
  const revision = useRef(draft?.revision);
  const [online, setOnline] = useState(draft?.mode !== "OFFLINE");
  const [rows, setRows] = useState<{key:number; q?: Question}[]>(initial.map((q, key) => ({ key, q })));
  const key = useRef(rows.length);
  const [message, setMessage] = useState("");
  function add(questions: (Question | undefined)[]) {
    if (!questions.length || questions.length + rows.length > 500) {
      setMessage("Choose at least one question and keep the total at 500 or fewer.");
      return;
    }
    changed(true);
    setRows([...rows, ...questions.map(q => ({ q, key: key.current++ }))]);
    setMessage(tr("Added ") + questions.length + tr(". Review the questions before saving."));
  }
  const save = useMutation({
    mutationFn: async ({form,data}: {form:HTMLFormElement;data:FormData}) => {
      const questions = online ? rows.map(({key}) => ({
        section: data.get("section"+key), prompt: data.get("prompt"+key),
        options: data.getAll("option"+key), correct_index: Number(data.get("answer"+key)),
        source: data.get("source"+key), explanation: data.get("explanation"+key),
        marks: Number(data.get("marks"+key)),
        translations:Object.fromEntries(["mr","hi"].filter(code=>["prompt","option","solution"].some(field=>
          data.getAll(code+field+key).some(value=>String(value).trim()))).map(code=>[code,{
            prompt:data.get(code+"prompt"+key), options:data.getAll(code+"option"+key), explanation:data.get(code+"solution"+key)
          }])) ,
      })) : initial;
      const result = await api<{title:string;revision:number}>(draft ? base+"/"+draft.id+"/draft?revision="+revision.current : base, {
        method: draft ? "PUT" : "POST", body: JSON.stringify({
          title: data.get("title"), subject: data.get("subject"), grade: data.get("grade"), mode: online ? "ONLINE" : "OFFLINE",
          duration_mins: Number(data.get("duration")), negative_marking: online ? Number(data.get("penalty")) : 0,
          proctoring_enabled: online && data.has("proctor"), show_solutions: online && data.has("solutions"),
          schedule: data.get("schedule"), questions,
          total_marks: online ? questions.reduce((sum, q) => sum + q.marks, 0) : Number(data.get("total")),
        }),
      });
      revision.current = result.revision;
      changed(false);
      if (!draft) { form.reset(); setRows([]); setOnline(true); }
      setMessage("");
      return result;
    },
    onSuccess: () => cache.invalidateQueries({queryKey:["exams"]}),
  });
  return <div className="mt-4 space-y-4 text-sm">
    <p className="sub">{tr("Review the draft before publishing. For a paid exam, add the draft to a product in the store first.")}</p>
    {online && <fieldset disabled={save.isPending}><QuestionPicker exams={exams} add={add} /></fieldset>}
    <form className="space-y-4 font-semibold" onChange={()=>changed(true)} onSubmit={e => { e.preventDefault(); save.mutate({form:e.currentTarget,data:new FormData(e.currentTarget)}); }}>
      <fieldset className="space-y-4" disabled={save.isPending}>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label>{tr("Exam title")}<input required maxLength={200} name="title" className="field" defaultValue={draft?.title} /></label>
        <label>{tr("Subject")}<input required maxLength={100} name="subject" className="field" defaultValue={draft?.subject} /></label>
        <label>{tr("Class")}<select name="grade" className="field" defaultValue={draft?.grade}>{grades.map(item => <option key={item} value={item}>{tr(item)}</option>)}</select></label>
        <label>{tr("Mode")}<select disabled={!!draft || rows.length>0} name="mode" className="field" value={online ? "ONLINE" : "OFFLINE"} onChange={e => setOnline(e.target.value === "ONLINE")}>
          <option value="ONLINE">{tr("Online")}</option><option value="OFFLINE">{tr("Offline")}</option>
        </select></label>
        <label>{tr("Duration in minutes")}<input required name="duration" className="field" type="number" min="1" max="720" defaultValue={draft?.duration_mins ?? 30} /></label>
        <label hidden={!online}>{tr("Penalty per wrong answer")}<input disabled={!online} required name="penalty" className="field" type="number" min="0" step=".01" defaultValue={draft?.negative_marking ?? 0} /></label>
        <label hidden={online}>{tr("Total marks")}<input disabled={online} required name="total" className="field" type="number" min=".01" step=".01" defaultValue={draft?.total_marks} /></label>
      </div>
      <label className="block">{tr("Admit card date, time and venue (optional)")}<input name="schedule" maxLength={160} className="field" defaultValue={draft?.schedule} /></label>
      <fieldset disabled={!online} hidden={!online} className="space-y-4">
        <label className="flex items-center gap-2"><input name="proctor" type="checkbox" defaultChecked={draft?.proctoring_enabled} /> {tr("Require fullscreen and track proctoring strikes")}</label>
        <label className="flex items-center gap-2"><input name="solutions" type="checkbox" defaultChecked={draft?.show_solutions} /> {tr("Show answers and explanations after submission, including before retakes")}</label>
        <p role="status" className="sub">{tr(message)}</p>
        {rows.map(({key,q}, i) => <fieldset className="rounded-xl border p-4" key={key}>
          <legend className="px-1 font-bold">{tr("Question")} {i+1}</legend>
          <div className="grid gap-3 sm:grid-cols-2">
            <label>{tr("Section")}<input required maxLength={100} className="field" name={"section"+key} defaultValue={q?.section ?? "General"} /></label>
            <label>{tr("Marks")}<input required type="number" min=".01" step=".01" defaultValue={q?.marks ?? 1} name={"marks"+key} className="field" /></label>
            <label className="sm:col-span-2">{tr("Question text")}<textarea required maxLength={10000} name={"prompt"+key} className="field" defaultValue={q?.prompt} /></label>
            {answers.map((a,j) => <label key={a}>{tr("Choice")} {a}<input required maxLength={1000} name={"option"+key} className="field" defaultValue={q?.options[j]} /></label>)}
            <label>{tr("Correct choice")}<select name={"answer"+key} className="field" required defaultValue={q?.correct_index ?? ""}>
              <option disabled value="">{tr("Choose one")}</option>
              {answers.map((choice, id) => <option key={id} value={id}>{choice}</option>)}
            </select></label>
            <label>{tr("Source and year")}<input name={"source"+key} maxLength={200} className="field" defaultValue={q?.source} /></label>
            <label className="sm:col-span-2">{tr("Solution")}<textarea name={"explanation"+key} maxLength={5000} className="field" defaultValue={q?.explanation} /></label>
          </div>
          {(["mr","hi"] as const).map(code=><details className="mt-3" key={code}>
            <summary className="cursor-pointer font-bold text-blue-700">{code==="mr"?"मराठी":"हिन्दी"} · {tr("Optional translation")}</summary>
            <p className="sub my-2">{tr("Translate all four choices in the original order.")}</p>
            <label>{tr("Question text")}<textarea lang={code} className="field" name={code+"prompt"+key} maxLength={10000} defaultValue={q?.translations?.[code]?.prompt}/></label>
            <div className="grid gap-2 sm:grid-cols-2">{answers.map((a,j)=><label key={a}>{a}
              <input lang={code} name={code+"option"+key} className="field" maxLength={1000} defaultValue={q?.translations?.[code]?.options[j]}/>
            </label>)}</div>
            <label>{tr("Solution")}<textarea lang={code} name={code+"solution"+key} className="field" maxLength={5000} defaultValue={q?.translations?.[code]?.explanation}/></label>
          </details>)}
          <button type="button" className="more mt-2" onClick={() => {changed(true);setRows(rows.filter(r => r.key !== key));setMessage("");}}>{tr("Remove question")} {i+1}</button>
        </fieldset>)}
        <button type="button" disabled={rows.length >= 500} onClick={() => add([undefined])} className="btn-outline">{tr("Add question")}</button>
      </fieldset>
      </fieldset>
      {save.error && <p role="alert" className="text-red-700">{tr(save.error.message)}</p>}
      {save.data && <p role="status" className="text-emerald-700">{tr("Saved")} {save.data.title} {tr("as a draft.")}</p>}
      <button className="btn" disabled={save.isPending || (online && !rows.length)}>{tr("Save draft")}</button>
    </form>
  </div>;
}

export default function ExamEditor({exams, dirty, changed}: {exams: Exam[]; dirty:boolean; changed:(dirty:boolean)=>void}) {
  const tr = useText();
  const [id,setId] = useState("");
  const discard=tr("Discard unsaved changes?");
  useEffect(()=>{
    if(!dirty) return;
    function warn(e:BeforeUnloadEvent){e.preventDefault(); e.returnValue = true;}
    function guard(e:MouseEvent){
      const link=e.target instanceof Element && e.target.closest("a");
      if(!link || link.target || link.hasAttribute("download") || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      if((link.pathname!==location.pathname || link.search!==location.search) && !confirm(discard)){
        e.preventDefault();e.stopPropagation();
      }
    }
    document.addEventListener("click",guard,true);
    window.addEventListener("beforeunload",warn);
    return ()=>{document.removeEventListener("click",guard,true);window.removeEventListener("beforeunload",warn);};
  },[dirty,discard]);
  const selected = useRef<Exam | undefined>(undefined);
  const current = exams.find(e => String(e.id) === id && !e.is_published);
  const draft = dirty ? selected.current : current;
  const questions = useQuery({
    queryKey: ["exams", Number(id), "bank", draft?.revision], enabled: !!draft,
    queryFn: () => api<Question[]>(base + "/" + id + "/questions"),
  });
  return <details className="panel">
    <summary className="cursor-pointer font-bold">{tr("Create or edit an exam")}</summary>
    <label className="mt-4 block text-sm font-semibold">{tr("Paper")}<select className="field" value={id} onChange={e=>{if(!dirty || confirm(tr("Discard unsaved changes?"))){selected.current=exams.find(p=>String(p.id)===e.target.value);changed(false);setId(e.target.value);}}}>
      <option value="">{tr("New exam")}</option>
      {id && !draft && <option value={id} disabled>{tr("Published exam")}</option>}
      {exams.filter(e=>!e.is_published).map(e=><option key={e.id} value={e.id}>{e.title} {tr("· Draft #")}{e.id}</option>)}
    </select></label>
    {dirty && <p role="status" className="mt-3 font-semibold text-amber-800">{tr("Save the draft before publishing.")}</p>}
    {id && !draft ? <p className="sub mt-4">{tr("This paper is published. Choose a new exam to continue.")}</p>
      : draft && !questions.data ? <p className="sub mt-4">{tr(questions.error?.message ?? "Loading draft…")}</p>
      : <PaperForm key={id} changed={value=>{if(value && !dirty)selected.current=current;changed(value);}} draft={draft} initial={questions.data ?? []} exams={exams}/>}
  </details>;
}
