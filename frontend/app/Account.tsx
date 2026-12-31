"use client";
import { useText } from "@/app/Locale";

import Link from "next/link";
import Script from "next/script";
import { Fragment, useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { api, session, type User } from "./api";
import { grades, classNameFor, exams } from "./exams/catalog";
import { Icon } from "./Icons";

const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY;
declare global {
  interface Window { turnstile?: {render:(el:HTMLElement,options:{sitekey:string})=>string; reset:(id:string)=>void; remove:(id:string)=>void} }
}

export default function Account({login=false, next, type}: {login?:boolean; next?:string; type?:string}) {
  const tr = useText();
  const destination = typeof next === "string" && /^\/(dashboard|sports|store)([/?#][a-zA-Z0-9/?#=&_-]*)?$/.test(next) ? next : "";
  const [tab,setTab] = useState(type === "staff" ? "staff" : type === "school" ? "school" : type === "sports" || destination.startsWith("/sports/") ? "sports" : "student");
  const [birth,setBirth] = useState("");
  const [reset,setReset] = useState(false);
  const [ready,setReady] = useState(false);
  const form = useRef<HTMLFormElement>(null);
  const challenge = useRef<HTMLDivElement>(null);
  const widget = useRef<string>("");
  const router = useRouter();
  const cache = useQueryClient();
  const school = tab === "school";
  const staff = !login && tab === "staff";
  const athlete = tab === "sports";
  const now = new Date();
  const adultDate = [now.getFullYear()-18, String(now.getMonth()+1).padStart(2,"0"), String(now.getDate()).padStart(2,"0")].join("-");
  const minor = !login && !school && !staff && birth > adultDate;
  const options = useQuery({queryKey:["auth-options"], queryFn:() => api<{verify_guardian:boolean; states:string[]; reset:boolean}>("/api/v1/auth/options"), retry:false});

  useEffect(() => {
    if (!ready || !siteKey || !challenge.current || !window.turnstile) return;
    widget.current = window.turnstile.render(challenge.current,{sitekey:siteKey});
    return () => window.turnstile?.remove(widget.current);
  }, [ready]);

  function send<T>(path:string, values:object) {
    const token = new FormData(form.current!).get("cf-turnstile-response");
    return api<T>("/api/v1/auth/" + path, {
      method:"POST", body:JSON.stringify(values), headers: token ? {"X-Turnstile":String(token)} : {},
    }).finally(() => { if (siteKey && ready) window.turnstile?.reset(widget.current); });
  }
  const code = useMutation({mutationFn: () => {
    const data = new FormData(form.current!);
    if (reset) return send("request-reset",{email:data.get("email")});
    return send("guardian-code",{email:data.get("email"),guardian_email:data.get("guardian_email")});
  }});
  const submit = useMutation({
    mutationFn:async (data:FormData) => {
      data.delete("cf-turnstile-response");
      const values: Record<string,unknown> = Object.fromEntries(data);
      if (reset) return send<void>("reset",values);
      if (staff) return send<void>("register/staff", {...values,adult:data.has("adult")});
      if (!values.state) delete values.state;
      if (!login && school) values.grade_scope = data.getAll("grade_scope");
      if (minor) values.guardian_consent = data.has("guardian_consent");
      return send<User>(login ? "login" : "register/"+tab,values);
    },
    onSuccess:user => {
      if (!user) {
        form.current?.reset();
        setReset(false);
        code.reset();
        return;
      }
      cache.clear();
      cache.setQueryData(session.queryKey,user);
      router.replace(destination || (athlete && !login ? "/dashboard?tab=sports" : "/dashboard"));
    },
  });
  const link = (login ? "/register" : "/login") + (destination ? "?next="+encodeURIComponent(destination) : "");
  const busy = submit.isPending || code.isPending;

  return <main className="bg-[#f3f7ff] px-4 py-10 sm:py-16">
    <div className={"panel mx-auto sm:p-9 " + (login ? "max-w-md" : "max-w-2xl")}>
      <h1 className="text-3xl font-extrabold">{tr(reset ? "Reset password" : login ? "Welcome back" : "Create your account")}</h1>
      <p className="sub mt-2 text-sm">{tr(reset ? "Request a code using your account email." : login ? "Sign in to access exams, passes and results." : "Choose how you’ll use Vidyadron.")}</p>
      {!login && <div className="mt-6 grid grid-cols-4 gap-1 rounded-xl bg-slate-100 p-1">
        {["student","school","sports","staff"].map(t => <button type="button" key={t} disabled={busy} aria-pressed={t===tab}
          onClick={() => { setTab(t); submit.reset(); code.reset(); }}
          className={"rounded-lg py-2.5 text-sm font-bold capitalize "+(t===tab?"bg-white text-blue-700 shadow-sm":"text-slate-600")}>{tr(t)}</button>)}
      </div>}
      <form ref={form} method="post" className="mt-6 grid gap-5 text-sm font-semibold" onSubmit={e => {e.preventDefault(); submit.mutate(new FormData(e.currentTarget));}}>
        <div className={"grid gap-4 "+(login ? "" : "sm:grid-cols-2")}>
          {!login && <label className="grid gap-2">{tr(school||staff?"Your name":athlete?"Athlete name":"Student name")}<input name="full_name" autoComplete="name" className="field" minLength={2} maxLength={160} required /></label>}
          {!login && <label className="grid gap-2">{tr("Mobile number")}<input className="field" type="tel" autoComplete="tel" placeholder={tr("10-digit mobile number")} name="mobile" required /></label>}
          <label className="grid gap-2">{tr("Email")}<input className="field" name="email" type="email" autoComplete="email" required /></label>
          {reset && <>
            <button disabled={busy} type="button" className="btn-outline" onClick={()=>code.mutate()}>{tr("Email reset code")}</button>
            {code.isSuccess && <p role="status">{tr("If your account exists, check your email for a code. It expires in 10 minutes.")}</p>}
            {code.error && <p role="alert" className="text-red-700">{tr(code.error.message)}</p>}
            <label className="grid gap-2">{tr("Reset code")}<input className="field" name="code" inputMode="numeric" pattern="[0-9]{6}" autoComplete="one-time-code" required /></label>
          </>}
          <label className="grid gap-2">{tr(reset?"New password":"Password")}<input key={String(reset)} className="field" type="password" name="password" autoComplete={login&&!reset?"current-password":"new-password"} minLength={login&&!reset?undefined:8} maxLength={128} placeholder={tr(login&&!reset?"":"At least 8 characters")} required /></label>
          {!login && (staff ? <Fragment key="staff">
            <label className="grid gap-2">{tr("Staff role")}<select className="field" name="role">
              <option value="COORDINATOR">{tr("Coordinator")}</option><option value="COACH_ACADEMY">{tr("Coach or sports academy")}</option>
            </select></label>
            <label className="grid gap-2">{tr("School, branch or academy")}<input name="organization_name" className="field" minLength={2} maxLength={200} required /></label>
            <label className="flex gap-2 leading-6 sm:col-span-2"><input name="adult" required type="checkbox" className="mt-1.5 self-start" />
              {tr("I am 18 or older and authorised to represent this organisation. Staff access requires administrator verification.")}</label>
          </Fragment> : school ? <Fragment key="school">
            <label className="grid gap-2 sm:col-span-2">{tr("School, coaching centre or education partner")}<input className="field" name="organization_name" minLength={2} required /></label>
            <label className="grid gap-2">{tr("Organisation email")}<input type="email" name="contact_email" className="field" required /></label>
            <label className="grid gap-2">{tr("Organisation mobile")}<input type="tel" name="contact_mobile" className="field" required /></label>
            <fieldset className="sm:col-span-2"><legend className="mb-3">{tr("Classes served")}</legend><div className="flex flex-wrap gap-2">
              {grades.map(g => <label key={g} className="flex cursor-pointer items-center gap-1 rounded-lg border px-2.5 py-1.5"><input type="checkbox" name="grade_scope" value={g}/>{tr(g)}</label>)}
            </div></fieldset>
          </Fragment> : <Fragment key="learner">
            <label className="grid gap-2">{tr("Class")}<select name="grade" className="field" defaultValue="" required>
              <option value="" disabled>{tr("Select class")}</option>{grades.map(g=><option key={g} value={g}>{tr(classNameFor(g))}</option>)}
            </select></label>
            <label className="grid gap-2">{tr(athlete?"Sport":"Interest")}<select key={tab} name={athlete?"sport_category":"interest_category"} defaultValue="" required className="field">
              <option value="" disabled>{tr("Choose an option")}</option>
              {(athlete?["Athletics","Chess","Badminton","Kabaddi","Kho-kho","Cricket","Football","Volleyball","Basketball","Other"]:["Mathematics","Science","English","General Knowledge",...exams.map(e=>e.title)]).map(v=><option key={v} value={v}>{tr(v)}</option>)}
            </select></label>
            <label className="grid gap-2">{tr("Date of birth")}<input className="field" type="date" name="date_of_birth" required value={birth} onChange={e=>setBirth(e.target.value)} /></label>
            <label className="grid gap-2">{tr("State for rankings (optional)")}<select className="field" name="state">
              <option value="">{tr("No state ranking")}</option>
              {options.data?.states?.map(state=><option key={state} value={state}>{tr(state)}</option>)}
            </select></label>
            {minor && <label className="grid gap-2">{tr("Parent or guardian email")}<input className="field" name="guardian_email" type="email" required /></label>}
          </Fragment>)}
        </div>
        {minor && <>
          <label className="flex items-start gap-3 text-sm font-medium leading-6"><input type="checkbox" name="guardian_consent" required className="mt-1.5" /> {tr("I am the parent or guardian. I agree to this student’s registration and the use of their contact, class, exam and sports records as described in the privacy notice.")}</label>
          {options.data?.verify_guardian && <div className="flex flex-wrap items-end gap-3">
            <label className="grid gap-2">{tr("Guardian code")}<input name="guardian_code" inputMode="numeric" pattern="[0-9]{6}" required className="field" /></label>
            <button disabled={busy} type="button" className="btn-outline" onClick={()=>code.mutate()}>{tr("Email code")}</button>
            {code.isSuccess && <p role="status">{tr("Code sent. It expires in 10 minutes.")}</p>}
            {code.error && <p role="alert" className="text-red-700">{tr(code.error.message)}</p>}
          </div>}
          {options.isError && <p role="alert" className="text-red-700">{tr("Couldn’t check consent settings.")} <button type="button" className="underline" onClick={()=>options.refetch()}>{tr("Retry")}</button></p>}
        </>}
        {siteKey && <><Script src="https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit" onReady={()=>setReady(true)}/><div ref={challenge}/></>}
        {!login && <p className="sub text-xs font-medium">{tr("By registering, you agree to the")} <Link href="/terms" className="underline">{tr("terms")}</Link> {tr("and")} <Link className="underline" href="/privacy">{tr("privacy notice")}</Link>.</p>}
        {staff && submit.isSuccess && <p role="status" className="rounded-lg bg-emerald-50 p-4 text-emerald-800">{tr("Application received. You can sign in after an administrator verifies your details.")}</p>}
        {submit.error && <p role="alert" className="text-red-700">{tr(submit.error.message)}</p>}
        {login && submit.isSuccess && !submit.data && <p role="status">{tr("Password updated. Sign in with your new password.")}</p>}
        <button className="btn" disabled={busy || (minor && !options.isSuccess)}>{tr(submit.isPending?"Please wait…":reset?"Set new password":login?"Log in":staff?"Apply for staff access":"Create account")} <Icon name="arrow" size={17}/></button>
        {login && options.data?.reset && <button type="button" disabled={busy} className="more" onClick={()=>{setReset(!reset);code.reset();submit.reset();}}>{tr(reset?"Back to login":"Forgot password?")}</button>}
      </form>
      <p className="sub mt-6 text-center text-sm">{tr(login?"New to Vidyadron?":"Already registered?")} <Link href={link} className="more">{tr(login?"Register":"Log in")}</Link></p>
    </div>
  </main>;
}
