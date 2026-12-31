"use client";
import { Text, useLanguage, useText } from "@/app/Locale";

import Link from "next/link";
import { Suspense, useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError, defaultAnnouncement, session, noticeQuery } from "../api";
import { Leaderboard } from "./Merit";
import Academics from "./Academics";
import Sports from "./Sports";
import Commerce from "./Commerce";
import Staff from "./Staff";
import Publications from "./Publications";
import { languages, type Language } from "../exams/languages";

const roles = {STUDENT:"Student",SCHOOL_ADMIN:"School administrator",COORDINATOR:"Coordinator",COACH_ACADEMY:"Academy coach",ADMIN:"Administrator"};
const tabs = {exams:"Academics",leaderboard:"Leaderboard",sports:"Sports",store:"Store",content:"Website",staff:"Staff"};

function HomepageEditor() {
  const lang = useLanguage();
  const tr = useText();
  return <section className="panel space-y-4">
    <h2 className="section-title">{tr("Homepage content")}</h2>
    <p className="sub text-sm">{tr("Each language has its own announcement and banner text.")}</p>
    {Object.entries(languages).map(([code,name])=><details key={code} open={code===lang}>
      <summary className="cursor-pointer font-semibold" lang={code}>{name}</summary>
      <HomepageForm edition={code as Language} />
    </details>)}
  </section>;
}

function HomepageForm({edition}: {edition: Language}) {
  const tr = useText();
  const content = useText(edition);
  const query = useQuery(noticeQuery(edition));
  const client = useQueryClient();
  const save = useMutation({
    mutationFn:(data:FormData|null)=>api("/api/v1/notice?lang="+edition,data?{method:"PUT",body:JSON.stringify(Object.fromEntries(data))}:{method:"DELETE"}),
    onSuccess:() => client.invalidateQueries({queryKey:noticeQuery(edition).queryKey}),
  });
  if (!query.data) return <p>{tr(query.error?.message ?? "Loading announcement…")}</p>;
  return <form key={JSON.stringify(query.data)} className="mt-4 grid max-w-2xl gap-5 text-sm font-semibold" onSubmit={e=>{e.preventDefault();save.mutate(new FormData(e.currentTarget));}}>
    <label className="grid gap-2">{tr("Announcement")}<input className="field" name="text" minLength={2} maxLength={100} required defaultValue={query.data.text || content(defaultAnnouncement)}/></label>
    <label className="grid gap-2">{tr("Link text")}<input className="field" name="label" minLength={2} maxLength={22} required defaultValue={query.data.label || content("Register now")}/></label>
    <label className="grid gap-2">{tr("Destination")}<select className="field" name="href" defaultValue={query.data.href || "/register"}>
      {["/register","/exams","/sports","/store","/downloads","/mock-tests","/dashboard"].map(href=><option key={href}>{href}</option>)}
    </select></label>
    <label className="grid gap-2">{tr("First banner description (blank restores default)")}<textarea className="field" name="banner" maxLength={125} defaultValue={query.data.banner}/></label>
    <label className="grid gap-2">{tr("Practice banner description")}<textarea className="field" name="practice_banner" maxLength={125} defaultValue={query.data.practice_banner}/></label>
    <label className="grid gap-2">{tr("Sports banner description")}<textarea className="field" name="sports_banner" maxLength={125} defaultValue={query.data.sports_banner}/></label>
    <button className="btn justify-self-start" disabled={save.isPending}>{tr("Publish changes")}</button>
    {query.data.text && <button type="button" className="more" disabled={save.isPending} onClick={()=>{if(confirm(tr("Restore the default homepage for this language?")))save.mutate(null);}}>{tr("Restore defaults")}</button>}
    {save.isSuccess && <p role="status">{tr("Homepage updated.")}</p>}
    {save.error && <p role="alert" className="text-red-700">{tr(save.error.message)}</p>}
  </form>;
}

function Portal() {
  const tr = useText();
  const router = useRouter();
  const requested = useSearchParams().get("tab");
  const {data:user,error,refetch} = useQuery(session);
  const expired = error instanceof ApiError && error.status === 401;
  useEffect(()=>{
    if (expired) router.replace("/login?next="+encodeURIComponent(location.pathname+location.search+location.hash));
  },[expired,router]);
  if (error && !expired) return <p className="panel">{tr("Couldn’t reach the account service.")} <button className="more" onClick={()=>refetch()}>{tr("Try again")}</button></p>;
  if (!user || error) return <p role="status">{tr("Checking your session…")}</p>;
  const visible = (Object.keys(tabs) as (keyof typeof tabs)[]).filter(tab =>
    tab === "leaderboard" ? user.role === "STUDENT" || user.role === "ADMIN" : user.role === "COACH_ACADEMY" ? tab === "sports" : !["content","staff"].includes(tab) || user.role === "ADMIN");
  const active = visible.find(t=>requested===t) || visible[0];
  return <>
    <p className="kicker">{tr(roles[user.role])} {tr("dashboard")}</p>
    <h1 className="title mt-3 break-words">{tr("Welcome,")} {user.full_name}</h1>
    {visible.length > 1 && <nav className="mt-7 flex flex-wrap gap-2" aria-label={tr("Dashboard")}>
      {visible.map(tab => <Link className={tab===active?"btn":"btn-outline"} key={tab} href={tab==="exams"?"/dashboard":"/dashboard?tab="+tab} aria-current={tab===active?"page":undefined}>{tr(tabs[tab])}</Link>)}
    </nav>}
    <div className="mt-10">
      {active==="leaderboard"?<Leaderboard userId={user.id} admin={user.role==="ADMIN"}/>:active==="exams"?<Academics user={user}/>:active==="sports"?<Sports user={user}/>:active==="store"?<Commerce user={user}/>:active==="staff"?<Staff/>:<div className="grid items-start gap-6 lg:grid-cols-2"><HomepageEditor/><Publications/></div>}
    </div>
  </>;
}

export default function Dashboard() {
  return <main className="bg-[#f5f8fd] py-12"><div className="wrap">
    <Suspense fallback={<p><Text>{"Loading dashboard…"}</Text></p>}><Portal/></Suspense>
  </div></main>;
}
