"use client";
import { useLanguage, useText } from "@/app/Locale";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { api, ApiError, API_URL, session, type User } from "../../api";
import { GuardianCode } from "../../dashboard/SharingControl";
import { eventFee, sportsPath, type SportsEvent } from "../events";

export default function Registration({ event }: { event: SportsEvent }) {
  const lang = useLanguage();
  const tr = useText();
  const { data: user, isLoading } = useQuery(session);
  const school = user?.role === "SCHOOL_ADMIN" || user?.role === "COORDINATOR";
  const athletes = useQuery({
    queryKey: ["school-athletes", user?.id], enabled: school,
    queryFn: () => api<Pick<User, "id" | "full_name">[]>(sportsPath + "/athletes"),
  });
  const client = useQueryClient();
  const signup = useMutation({
    mutationFn: (form: FormData) => api<{id: number}>(`${sportsPath}/events/${event.id}/register`, {
      headers: form.has("guardian") ? {"X-Guardian-Code":String(form.get("guardian"))} : {},
      method: "POST", body: JSON.stringify({
        athlete_id: school ? Number(form.get("athlete")) : user?.id,
        category: form.get("category"), age_group: form.get("age_group"),
        permission: form.has("permission"), coach_consent: form.has("coach_consent"),
      }),
    }),
    onSuccess: () => client.invalidateQueries({ queryKey: ["sports-entries"] }),
  });

  if (isLoading || athletes.isLoading) return <p role="status">{tr("Checking registration…")}</p>;
  if (!user) return <div className="grid gap-3">
    <p className="mb-2 leading-7 text-slate-600">{tr("Choose an age group and category after signing in with a student or school account.")}</p>
    <Link className="btn" href={`/login?next=/sports/${event.id}`}>{tr("Log in to register")}</Link>
    <Link className="btn-outline" href={`/register?next=/sports/${event.id}`}>{tr("Create an account")}</Link>
  </div>;
  if (!school && user.role !== "STUDENT") return <Link className="btn-outline" href="/dashboard?tab=sports">{tr("Go to your sports dashboard")}</Link>;
  if (athletes.error) return <p role="alert" className="text-red-700">{tr(athletes.error.message)}</p>;
  if (school && !athletes.data?.length) return <p>{tr("Ask your students to connect to your school using the code in your")} <Link className="underline" href="/dashboard">{tr("dashboard")}</Link>.</p>;
  if (signup.data) return <div className="grid gap-4">
    <p role="status">{tr("Registration confirmed. Your pass is ready.")}</p>
    <a className="btn" href={`${API_URL}${sportsPath}/entries/${signup.data.id}/pass?lang=${lang}`}>{tr("Download pass (PDF)")}</a>
    <Link className="btn-outline" href="/dashboard?tab=sports">{tr("View all passes")}</Link>
    {school && <button className="font-bold text-[#2356df]" onClick={() => signup.reset()}>{tr("Register another athlete")}</button>}
  </div>;

  return <form className="grid gap-4 text-sm" onSubmit={e => {
    e.preventDefault();
    signup.mutate(new FormData(e.currentTarget));
  }}>
    {school ? <label className="grid gap-2 font-bold">{tr("Student")}
      <select name="athlete" required className="field" defaultValue="">
        <option disabled value="">{tr("Select a student")}</option>
        {athletes.data?.map(a => <option key={a.id} value={a.id}>{a.full_name} (#{a.id})</option>)}
      </select>
    </label> : <p>{tr("Registering as")} <b>{user.full_name}</b></p>}
    <label className="grid gap-2 font-bold">{tr("Category")}
      <select required className="field" name="category">{event.categories.map(c => <option key={c} value={c}>{tr(c)}</option>)}</select>
    </label>
    <label className="grid gap-2 font-bold">{tr("Age group on event day")}
      <select required className="field" defaultValue="" name="age_group">
        <option value="" disabled>{tr("Select age group")}</option>
        {event.age_groups.map(group => <option key={group} value={group}>{tr(group)}</option>)}
      </select>
    </label>
    <label className="flex items-start gap-2 leading-6">
      <input className="mt-1 h-4 w-4 shrink-0" name="permission" type="checkbox" required />
      {tr("I confirm the age group is accurate and the athlete or their parent or guardian has approved participation.")}
    </label>
    {!school && <label className="flex items-start gap-2 leading-6">
      <input className="mt-1 h-4 w-4 shrink-0" name="coach_consent" type="checkbox" onChange={()=>signup.reset()} />
      {tr("I have permission to share the athlete’s name, age group and result with an assigned coach for guidance (optional).")}
    </label>}
    {!!event.amount_paise && <p className="leading-6 text-slate-600">
      {tr(school && event.school_amount_paise
        ? "Use a school licence or the athlete’s individual purchase to register."
        : "An individual purchase on the athlete’s account is required before registration.")}{" "}
      <Link className="font-bold text-[#2356df]" href={`/store#sports-${event.id}`}>{tr("Store ·")} {school && event.school_amount_paise ? "₹"+(event.school_amount_paise/100).toLocaleString("en-IN")+tr(" per school") : tr(eventFee(event))+tr(" per athlete")} →</Link>
    </p>}
    {signup.error && <p role="alert" className="text-red-700">{tr(signup.error.message)}</p>}
    {signup.error instanceof ApiError && signup.error.status === 428 && <GuardianCode />}
    <button className="btn" disabled={signup.isPending}>{tr(signup.isPending ? "Registering…" : event.demo ? "Create a demo pass" : "Confirm registration")}</button>
    <Link className="text-center font-bold text-[#2356df]" href="/dashboard?tab=sports">{tr("Already registered? View passes")}</Link>
  </form>;
}
