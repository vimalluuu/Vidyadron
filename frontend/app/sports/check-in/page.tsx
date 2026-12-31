"use client";
import { useText } from "@/app/Locale";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { api, session } from "../../api";
import { sportsPath } from "../events";

type Ticket = { name: string; event: string; category: string; age_group: string };

export default function CheckIn() {
  const tr = useText();
  const { data: user, isLoading } = useQuery(session);
  const [code, setCode] = useState("");
  const client = useQueryClient();
  useEffect(() => {
    const token = window.location.hash.slice(1);
    if (/^[a-f0-9]{24}$/.test(token)) setCode(token);
  }, []);
  const pass = useMutation({
    mutationFn: (confirm: boolean) => api<Ticket>(`${sportsPath}/check-in?confirm=${confirm}`, {
      method: "POST", body: JSON.stringify({ code: code.trim().toLowerCase() }),
    }),
    onSuccess: (_, confirmed) => {
      if (confirmed) client.invalidateQueries({ queryKey: ["sports-entries"] });
    },
  });
  const checkedIn = pass.isSuccess && pass.variables;
  return <main className="mx-auto max-w-lg px-6 py-12">
    <section className="panel">
      <p className="text-xs font-bold uppercase tracking-widest text-[#2356df]">{tr("Event staff")}</p>
      <h1 className="mb-6 mt-2 text-3xl font-extrabold">{tr("Athlete check-in")}</h1>
      {isLoading ? <p>{tr("Checking access…")}</p> : !user ? <>
        <p className="mb-4">{tr("Sign in as an administrator or coordinator and scan the pass again.")}</p>
        <Link className="btn" href="/login?next=/sports/check-in">{tr("Staff login")}</Link>
      </> : !["ADMIN", "COORDINATOR"].includes(user.role) ? <p>{tr("Only event staff can verify passes. Show the QR code to a coordinator at the venue.")}</p>
      : <form className="grid gap-4" onSubmit={e => { e.preventDefault(); pass.mutate(!!pass.data); }}>
        <label className="grid gap-2 font-semibold">{tr("Code on the athlete pass")}
          <input required className="field font-mono" pattern="[A-Fa-f0-9]{24}" autoComplete="off" value={code}
            disabled={pass.isPending || checkedIn} onChange={e => { pass.reset(); setCode(e.target.value.trim()); }} />
        </label>
        {pass.data && <div className="rounded-xl bg-blue-50 p-4 leading-7" role="status">
          <p className="font-bold">{tr(checkedIn ? "Checked in" : "Pass verified. Confirm the athlete’s identity.")}</p>
          <p>{pass.data.name} · {tr(pass.data.event)}</p>
          <p>{tr(pass.data.category)} · {tr(pass.data.age_group)}</p>
        </div>}
        {pass.error && <p role="alert" className="text-red-700">{tr(pass.error.message)}</p>}
        {checkedIn ? <button className="btn" type="button" onClick={() => {
          window.history.replaceState(null, "", window.location.pathname);
          setCode(""); pass.reset();
        }}>{tr("Next athlete")}</button>
        : <button className="btn" disabled={pass.isPending}>{tr(pass.isPending ? "Checking…" : pass.data ? "Confirm attendance" : "Verify pass")}</button>}
      </form>}
    </section>
    <Link className="mt-6 inline-block font-semibold text-[#2356df]" href="/dashboard?tab=sports">{tr("← Sports dashboard")}</Link>
  </main>;
}
