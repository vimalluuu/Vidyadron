"use client";
import { useText } from "@/app/Locale";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "../api";
import { Icon } from "../Icons";

type Credential = { exam: string; date: string; initials: string };

export default function Verification() {
  const tr = useText();
  const [code, setCode] = useState("");
  const [input, setInput] = useState("");
  useEffect(() => {
    function fromHash() {
      const value = location.hash.slice(1);
      setCode(value);
      setInput(value);
    }
    fromHash();
    window.addEventListener("hashchange", fromHash);
    return () => window.removeEventListener("hashchange", fromHash);
  }, []);
  const valid = /^\d{1,10}-[a-f0-9]{32}$/.test(code);
  const result = useQuery({
    queryKey: ["verification", code], enabled: valid, retry: false,
    queryFn: () => api<Credential>(`/api/v1/exams/verify/${code}`),
  });
  return <main className="mx-auto min-h-[65vh] max-w-xl px-5 py-16">
    <h1 className="text-3xl font-extrabold">{tr("Verify a certificate")}</h1>
    <p className="mt-3 text-slate-600">{tr("Scan the QR code on a Vidyadron certificate of participation or paste its verification link below.")}</p>
    <form className="mt-6 grid gap-3" onSubmit={event => {
      event.preventDefault();
      setCode(input.trim().split("#").pop() ?? "");
    }}>
      <label className="grid gap-2 text-sm font-bold">{tr("Verification link or code")}
        <input required className="field" value={input} onChange={event => { setInput(event.target.value); setCode(""); }} />
      </label>
      <button className="btn" disabled={result.isFetching}>{tr(result.isFetching ? "Checking…" : "Verify certificate")}</button>
    </form>
    {code && (!valid || result.isError) && <p role="alert" className="mt-5 text-red-700">{tr(result.error?.message ?? "Invalid code. Copy the full verification link.")}</p>}
    {result.data && <section role="status" className="panel mt-6">
      <p className="flex items-center gap-2 font-bold text-emerald-700"><Icon name="check" /> {tr("Participation verified")}</p>
      <h2 className="mt-3 text-xl font-extrabold">{tr(result.data.exam)}</h2>
      <p className="mt-2 text-sm">{tr("Participant initials")} {result.data.initials} · {result.data.date}</p>
      <p className="mt-4 text-sm text-slate-600">{tr("This record confirms participation only. It confers no degree or government-recognised qualification.")}</p>
    </section>}
  </main>;
}
