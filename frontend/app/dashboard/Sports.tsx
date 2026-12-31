"use client";
import { LocalDate, useLanguage, useText } from "@/app/Locale";

import {useState} from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, API_URL, type User } from "../api";
import { eventFee, getEvents, sportsPath, type SportsEvent } from "../sports/events";
import SharingControl from "./SharingControl";

type Entry = {
  withdrawn?:boolean; event_title:string; cancelled:boolean; id: number; event_id: number; name: string; category: string; age_group: string;
  checked_in: boolean; score?: string | null; medal?: string | null; talent?: string | null;
  coach?: string | null; coach_id?: number; coach_consent?: boolean;
};
type Coach = Pick<User, "id" | "full_name">;

export default function Sports({ user }: { user: Pick<User, "id" | "role" | "full_name"> }) {
  const lang = useLanguage();
  const tr = useText();
  const admin = user.role === "ADMIN";
  const staff = admin || user.role === "COORDINATOR";
  const coach = user.role === "COACH_ACADEMY";
  const client = useQueryClient();
  const [editing,setEditing]=useState<SportsEvent>();
  const events = useQuery({ queryKey: ["sports-events",admin], queryFn: admin?()=>api<SportsEvent[]>(sportsPath+"/events/manage"):getEvents });
  const entries = useQuery({
    queryKey: ["sports-entries", user.id],
    queryFn: () => api<Entry[]>(sportsPath + "/entries"),
  });
  const coaches = useQuery({
    queryKey: ["sports-coaches"], enabled: admin,
    queryFn: () => api<Coach[]>(sportsPath + "/coaches"),
  });
  const refreshEvents = () => Promise.all(["sports-events","sports-entries","products","store-resources"].map(k=>client.invalidateQueries({queryKey:[k]})));
  const archive=useMutation({
    mutationFn:(e:SportsEvent)=>api(sportsPath+"/events/"+e.id+"?archived="+!e.archived,{method:"PATCH"}),
    onSuccess:refreshEvents,
  });
  const open = useMutation({
    mutationFn: ({ id, accepting }: { id: number; accepting: boolean }) =>
      api(`${sportsPath}/events/${id}?accepting=${!accepting}`, { method: "PUT" }),
    onSuccess: refreshEvents,
  });
  const create = useMutation({
    mutationFn: (form: FormData) => api(sportsPath + "/events"+(editing?"/"+editing.id:""), {
      method: editing?"PATCH":"POST", body: JSON.stringify({
        ...Object.fromEntries(form), categories: String(form.get("categories")).split(","),
        age_groups: String(form.get("age_groups")).split(","),
      }),
    }),
    onSuccess: refreshEvents,
  });

  if (events.isLoading || entries.isLoading) return <p role="status">{tr("Loading sports trials…")}</p>;
  if (events.error || entries.error) return <p role="alert" className="text-red-700">{tr("Unable to load trials. Reload this page to try again.")}</p>;
  const trials = events.data ?? [];
  return <section className="grid gap-5">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <h2 className="text-2xl font-extrabold">{tr(staff ? "Event management" : coach ? "Assigned athletes" : "Sports passes & results")}</h2>
      {staff ? <Link className="btn" href="/sports/check-in">{tr("Verify an athlete pass")}</Link>
        : <Link className="btn-outline" href="/sports">{tr("Browse sports trials →")}</Link>}
    </div>

    {admin && <details className="panel" id="trial-editor" open={!!editing}>
      <summary className="cursor-pointer font-bold text-[#2356df]">{tr(editing?"Edit event":"Publish a new trial")}</summary>
      <p className="mt-3 text-sm leading-6">{tr("New trials appear publicly with registration closed. For paid trials, link an entry in the store before opening registration.")}</p>
      <form key={editing?.id??0} className="mt-4 grid gap-4 text-sm font-semibold sm:grid-cols-2" onSubmit={async e => {
        e.preventDefault();
        const form = e.currentTarget;
        create.mutate(new FormData(form), { onSuccess: () => { form.reset();setEditing(undefined); } });
      }}>
        <label className="grid gap-2">{tr("Event title")}<input className="field" name="title" required defaultValue={editing?.title} maxLength={120} /></label>
        <label className="grid gap-2">{tr("Sport")}<input className="field" name="sport" required defaultValue={editing?.sport} maxLength={50} /></label>
        <label className="grid gap-2">{tr("Venue")}<input className="field" name="venue" required defaultValue={editing?.venue} maxLength={200} /></label>
        <label className="grid gap-2">{tr("Date in India")}<input className="field" name="event_date" defaultValue={editing?.event_date} type="date" required /></label>
        <label className="grid gap-2">{tr("Categories, separated by commas")}<input className="field" name="categories" defaultValue={editing?.categories.join(", ")} required placeholder={tr("Singles, Doubles")} /></label>
        <label className="grid gap-2">{tr("Age groups, separated by commas")}<input className="field" name="age_groups" defaultValue={editing?.age_groups.join(", ")} required placeholder={tr("Under 16, Open")} /></label>
        <button className="btn justify-self-start" disabled={create.isPending}>{tr(editing?"Save changes":"Publish trial")}</button>
        {editing && <button type="button" className="more" onClick={()=>{setEditing(undefined);create.reset();}}>{tr("Cancel")}</button>}
        {create.error && <p role="alert" className="text-red-700">{tr(create.error.message)}</p>}
        {create.isSuccess && <p role="status" className="text-emerald-700">{tr("Event saved.")}</p>}
      </form>
    </details>}

    {staff && <div className="panel">
      <h3 className="text-lg font-bold">{tr("Trial calendar")}</h3>
      <p className="my-3 text-sm leading-6 text-slate-600">{tr("For offline check-in, print a private roster and compare each pass code and name. Record attendance online when connected.")}</p>
      {archive.error && <p role="alert">{tr(archive.error.message)}</p>}
      {open.error && <p role="alert" className="text-red-700">{tr(open.error.message)}</p>}
      {!trials.length && <p>{tr("No events have been published.")}</p>}
      <div className="divide-y divide-slate-100">{trials.map(e => <div key={e.id} className="flex flex-wrap items-center justify-between gap-4 py-4">
        <div>
          {e.archived?<b>{e.title} · {tr("Cancelled")}</b>:<Link className="font-bold hover:underline" href={`/sports/${e.id}`}>{e.title}</Link>}
          <p className="mt-1 text-sm text-slate-600"><LocalDate value={e.event_date}/> · {tr(eventFee(e))} · {tr(e.is_open ? "Open" : "Closed")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <a className="font-semibold text-[#2356df]" href={`${API_URL}${sportsPath}/events/${e.id}/roster?lang=${lang}`}>{tr("Roster (PDF)")}</a>
          {admin && !e.archived && <button className="more" onClick={()=>{create.reset();setEditing(e);document.getElementById("trial-editor")?.scrollIntoView();}}>{tr("Edit event")}</button>}
          {admin && <button className="more" disabled={archive.isPending} onClick={()=>{if(e.archived || confirm(tr("Cancel this event and close registration?")))archive.mutate(e);}}>{tr(e.archived?"Restore":"Cancel event")}</button>}
          {admin && !e.archived && <button className="btn-outline" disabled={open.isPending} onClick={() => open.mutate(e)}>
            {tr(e.accepting ? "Close registration" : "Open registration")}
          </button>}
        </div>
      </div>)}</div>
    </div>}

    {admin && <h3 className="text-xl font-extrabold">{tr("Trial results & coaching")}</h3>}
    {coaches.error && <p role="alert">{tr("Unable to load the coach list. Try again before assigning an athlete.")}</p>}
    {entries.data?.length === 0 && <div className="panel text-slate-600">
      {tr(coach ? "No athletes have been assigned to you." : "Registrations and results will appear here.")}
    </div>}
    <div className="grid gap-4">
      {entries.data?.map(entry => {
        const trial = trials.find(e => e.id === entry.event_id);
        return <article key={entry.id} className="panel">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="min-w-0 break-words">
              <p className="mb-1 text-sm font-semibold text-[#2356df]">{tr("Pass #")}{entry.id} · {entry.event_title} {entry.cancelled && tr("Cancelled")} {trial && <>· <LocalDate value={trial.event_date}/></>}</p>
              <h3 className="text-xl font-extrabold">{entry.name}</h3>
              <p className="mt-2 text-sm text-slate-600">{tr(entry.category)} · {tr(entry.age_group)} · {tr(entry.checked_in ? "Checked in" : "Registered")}</p>
            </div>
            {!admin && !coach && !entry.cancelled && <a className="btn-outline" href={`${API_URL}${sportsPath}/entries/${entry.id}/pass?lang=${lang}`}>{tr("Download pass (PDF)")}</a>}
          </div>
          {entry.score && <div className="mt-4 rounded-xl bg-blue-50 p-4 text-sm leading-7">
            <p><b>{tr(entry.withdrawn?"Hidden":"Result")}</b> {entry.score} {entry.medal && " · " + tr(entry.medal) + tr(" medal")}</p>
            {entry.talent && <p><b>{tr("Talent")}</b> {entry.talent}</p>}
            {entry.coach && !coach && <p><b>{tr("Assigned coach")}</b> {entry.coach}</p>}
          </div>}
          {user.role==="STUDENT" && <div className="mt-4">
            <SharingControl checked={!!entry.coach_consent} path={sportsPath+"/entries/"+entry.id+"/coach-consent?enabled="+!entry.coach_consent}
              label={tr("Allow an assigned coach to see my name, age group and trial result. Under 18s need guardian approval. Turning this off removes the assignment.")}
              refresh={()=>client.invalidateQueries({queryKey:["sports-entries"]})} />
          </div>}
          {admin && entry.checked_in && coaches.data && <Evaluation entry={entry} coaches={coaches.data} />}
        </article>;
      })}
    </div>
  </section>;
}

function Evaluation({ entry, coaches }: { entry: Entry; coaches: Coach[] }) {
  const tr = useText();
  const client = useQueryClient();
  const visibility=useMutation({
    mutationFn:()=>api(sportsPath+"/entries/"+entry.id+"/result?withdrawn="+!entry.withdrawn,{method:"PATCH"}),
    onSuccess:()=>client.invalidateQueries({queryKey:["sports-entries"]}),
  });
  const save = useMutation({
    mutationFn: (form: FormData) => api(`${sportsPath}/entries/${entry.id}/result`, {
      method: "PUT", body: JSON.stringify({
        score: form.get("score"), medal: form.get("medal") || null, talent: form.get("talent") || null,
        coach_id: Number(form.get("coach_id")) || null,
      }),
    }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["sports-entries"] }),
  });
  return <details className="mt-5">
    <summary className="cursor-pointer font-bold text-[#2356df]">{tr(entry.score ? "Edit result" : "Record result")}</summary>
    {entry.score && <button className="more mt-2" disabled={visibility.isPending} onClick={()=>visibility.mutate()}>{tr(entry.withdrawn?"Republish":"Withdraw result")}</button>}
    {visibility.error && <p role="alert">{tr(visibility.error.message)}</p>}
    <form className="mt-4 grid gap-4 text-sm font-semibold sm:grid-cols-2" onChange={() => save.reset()} onSubmit={e => {
      e.preventDefault();
      save.mutate(new FormData(e.currentTarget));
    }}>
      <label className="grid gap-2">{tr("Score or time")}<input className="field" maxLength={50} required name="score" defaultValue={entry.score ?? ""} /></label>
      <label className="grid gap-2">{tr("Medal")}
        <select className="field" name="medal" defaultValue={entry.medal ?? ""}>
          <option value="">{tr("No medal")}</option><option value="Gold">{tr("Gold")}</option><option value="Silver">{tr("Silver")}</option><option value="Bronze">{tr("Bronze")}</option>
        </select>
      </label>
      <label className="grid gap-2">{tr("Talent tag")}<input className="field" maxLength={50} name="talent" defaultValue={entry.talent ?? ""} /></label>
      <label className="grid gap-2">{tr("Assigned coach")}
        <select disabled={!entry.coach_consent} className="field" name="coach_id" defaultValue={entry.coach_id ?? ""}>
          <option value="">{tr(entry.coach_consent ? "Unassigned" : "Sharing not approved")}</option>
          {coaches.map(coach => <option key={coach.id} value={coach.id}>{coach.full_name} (#{coach.id})</option>)}
        </select>
      </label>
      <button className="btn justify-self-start" disabled={save.isPending}>{tr("Save result")}</button>
      {save.error && <p role="alert" className="text-red-700">{tr(save.error.message)}</p>}
      {save.isSuccess && <p role="status" className="text-emerald-700">{tr("Result saved.")}</p>}
    </form>
  </details>;
}
