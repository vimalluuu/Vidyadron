"use client";
import { LocalDate, useLanguage, useText } from "@/app/Locale";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, API_URL } from "../api";
import { Access, Product, Kind, kinds, purchases, rupees, store } from "../store/catalog";

type Resources = {
  storage: boolean; checkout: boolean; mode: "live" | "test";
  exams: { id: number; title: string; mode: string }[];
  events: { id: number; title: string; date: string }[];
};

function NewProduct() {
  const tr = useText();
  const [kind, setKind] = useState<Kind>("exam_entry");
  const client = useQueryClient();
  const resources = useQuery({ queryKey: ["store-resources"], queryFn: () => api<Resources>(store + "/resources") });
  const publish = useMutation({
    mutationFn: (form: HTMLFormElement) => {
      const data = new FormData(form);
      return api(store + "/products", { method: "POST", body: JSON.stringify({
        title: data.get("title"), kind,
        amount_paise: Math.round(Number(data.get("price")) * 100),
        school_amount_paise: data.get("licence") ? Math.round(Number(data.get("licence")) * 100) : null,
        exam_ids: data.getAll("exam").map(Number), event_id: Number(data.get("event")) || null,
        pdf_key: data.get("key"),
      }) });
    },
    onSuccess: (_, form) => {
      form.reset();
      setKind("exam_entry");
      resources.refetch();
      client.invalidateQueries({ queryKey: ["products"] });
    },
  });
  if (resources.isPending) return <p role="status">{tr("Loading available content…")}</p>;
  if (resources.isError) return <p role="alert">{tr(resources.error.message)}</p>;
  const { events, exams, storage, checkout, mode } = resources.data;
  const academic = kind === "exam_entry" || kind === "mock_test_pack";
  const options = exams.filter(exam => kind === "exam_entry" || exam.mode === "ONLINE");
  const unavailable = academic ? !options.length : kind === "sports_event_entry" ? !events.length : !storage;
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    publish.mutate(event.currentTarget);
  }
  return <form className="panel grid gap-5 p-6 text-sm md:grid-cols-2" onSubmit={submit}>
    <div className="md:col-span-2">
      <h3 className="text-lg font-extrabold">{tr("Create a paid product")}</h3>
      <p className="mt-2 text-slate-600">{tr("Set prices before publishing exams or opening sports registration. A pack appears once all its exams are published.")}</p>
      {!checkout && <p className="mt-2 font-semibold text-amber-800">{tr("Checkout is disabled. Configure Razorpay before making paid entries available.")}</p>}
      {checkout && mode === "test" && <p className="mt-2 font-semibold text-amber-800">{tr("Test checkout is enabled. No real payments will be collected.")}</p>}
    </div>
    <label className="grid gap-2 font-semibold">{tr("Product type")}
      <select className="field" value={kind} onChange={event => { setKind(event.target.value as Kind); publish.reset(); }}>
        {Object.entries(kinds).map(([key, label]) => <option value={key} key={key}>{tr(label)}</option>)}
      </select>
    </label>
    <label className="grid gap-2 font-semibold">{tr("Title")}
      <input className="field" name="title" minLength={2} maxLength={200} required />
    </label>
    <div className="md:col-span-2" key={kind}>
      {academic ? <fieldset className="grid gap-3">
        <legend className="mb-2 font-semibold">{tr(kind === "exam_entry" ? "Select a draft exam" : "Select online draft exams")}</legend>
        {!options.length && <p>{tr("Create an exam draft under Academics first.")}</p>}
        {options.map(exam => <label key={exam.id} className="flex items-center gap-2">
          <input type={kind === "exam_entry" ? "radio" : "checkbox"} name="exam" value={exam.id} required={kind === "exam_entry"} />
          #{exam.id} · {tr(exam.title)} · {tr(exam.mode)}
        </label>)}
      </fieldset> : kind === "sports_event_entry" ?
        events.length ? <label className="grid gap-2 font-semibold">{tr("Sports event")}
          <select required className="field" name="event" defaultValue="">
            <option disabled value="">{tr("Choose an event")}</option>
            {events.map(event => <option key={event.id} value={event.id}>{tr(event.title)} · <LocalDate value={event.date}/></option>)}
          </select>
        </label> : <p>{tr("Create an event under Sports and keep registration closed until the price is set.")}</p>
        : storage ? <label className="grid gap-2 font-semibold">{tr("Private PDF key")}
          <input name="key" className="field" placeholder="pyq/english-2026.pdf" required maxLength={255} />
        </label> : <p>{tr("Configure private R2 storage and upload an approved PDF under pyq/ first.")}</p>}
    </div>
    <label className="grid gap-2 font-semibold">{tr("Student price (₹)")}
      <input className="field" name="price" type="number" min="1" step="0.01" max="21474836.47" required />
    </label>
    {kind !== "pyq_pdf" && <label key={kind+"-licence"} className="grid gap-2 font-semibold">{tr("School licence (₹, optional)")}
      <input className="field" name="licence" type="number" min="1" step="0.01" max="21474836.47" placeholder={tr("Leave blank for individual access only")} />
    </label>}
    <div className="md:col-span-2">
      <button className="btn" disabled={unavailable || publish.isPending}>{tr(publish.isPending ? "Saving…" : "Create product")}</button>
      {publish.isError && <p role="alert" className="mt-3 text-red-700">{tr(publish.error.message)}</p>}
      {publish.isSuccess && <p role="status" className="mt-3 font-semibold text-emerald-700">{tr("Product created.")}</p>}
    </div>
  </form>;
}

type Listing=Pick<Product,"id"|"title"|"kind"|"contents"|"amount_paise"|"school_amount_paise"> & {
  ready:boolean; archived:boolean; locked:boolean;
};

function Inventory(){
  const tr=useText();
  const cache=useQueryClient();
  const [search,setSearch]=useState("");
  const items=useQuery({queryKey:["products","inventory"],queryFn:()=>api<Listing[]>(store+"/inventory")});
  const edit=useMutation({
    mutationFn:({item,action}:{item:Listing;action:FormData|"pause"|"delete"})=>{
      const body=action instanceof FormData? JSON.stringify({
        title:action.get("title"), amount_paise:Math.round(Number(action.get("price"))*100),
        school_amount_paise:action.get("school")? Math.round(Number(action.get("school"))*100):null,
      }):undefined;
      return api(store+"/products/"+item.id+(action==="pause"?"?archived="+!item.archived:""),
        {method:action==="delete"?"DELETE":"PUT",body});
    },
    onSuccess:()=>Promise.all(["products","store-resources","sports-events"].map(k=>cache.invalidateQueries({queryKey:[k]}))),
  });
  return <section className="panel grid gap-4 text-sm">
    <h3 className="section-title">{tr("Product inventory")}</h3>
    <input type="search" className="field" value={search} onChange={e=>setSearch(e.target.value)} placeholder={tr("Search products")} aria-label={tr("Search products")}/>
    {items.isPending && <p>{tr("Loading available content…")}</p>}
    {items.error && <p role="alert">{tr(items.error.message)}</p>}
    {items.data?.length===0 && <p>{tr("No products yet.")}</p>}
    {items.data?.filter(p=>[p.title,...p.contents].join(" ").toLowerCase().includes(search.trim().toLowerCase())).map(item=>
      <article key={item.id} className="space-y-3 break-words border-t pt-4">
        <p className="kicker">{tr(kinds[item.kind])} · {tr(item.archived?"Paused":item.ready?"Listed":"Waiting for content")}</p>
        <h4 className="text-lg font-bold">{item.title} · {rupees(item.amount_paise)} {item.school_amount_paise && " · "+tr("School licence")+" "+rupees(item.school_amount_paise)}</h4>
        <p>{item.contents.join(" · ")}</p>
        <div className="flex flex-wrap gap-4">
          <button className="more" disabled={edit.isPending} onClick={()=>edit.mutate({item,action:"pause"})}>{tr(item.archived?"Resume sales":"Pause sales")}</button>
          {!item.locked && <button className="more text-red-700" disabled={edit.isPending} onClick={()=>{if(confirm(tr("Delete this unused product and release its content?")))edit.mutate({item,action:"delete"});}}>{tr("Delete product")}</button>}
        </div>
        {item.locked?<p className="sub">{tr("Products with orders can only be paused.")}</p>:<details>
          <summary className="cursor-pointer font-bold">{tr("Edit product")}</summary>
          <form className="mt-3 grid gap-3 sm:grid-cols-2" onSubmit={e=>{e.preventDefault();edit.mutate({item,action:new FormData(e.currentTarget)});}}>
            <label>{tr("Title")}<input className="field" name="title" defaultValue={item.title} minLength={2} maxLength={200} required/></label>
            <label>{tr("Price")} (₹)<input className="field" name="price" type="number" min={1} max="21474836.47" step=".01" defaultValue={item.amount_paise/100} required/></label>
            {item.kind!=="pyq_pdf" && <label>{tr("School licence")} (₹)<input className="field" name="school" type="number" min={1} step=".01" max="21474836.47" defaultValue={item.school_amount_paise?item.school_amount_paise/100:""}/></label>}
            <button className="btn self-end" disabled={edit.isPending}>{tr("Save changes")}</button>
          </form>
        </details>}
        {edit.variables?.item.id===item.id && edit.error && <p role="alert">{tr(edit.error.message)}</p>}
      </article>)}
  </section>;
}

export default function Commerce({ user }: { user: { id: number; role: string; full_name: string } }) {
  const lang = useLanguage();
  const tr = useText();
  const admin = user.role === "ADMIN";
  const orders = useQuery(purchases(admin ? undefined : user.id));
  return <section className="grid gap-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="text-2xl font-extrabold">{tr(admin ? "Digital products" : "My purchases")}</h2>
      <Link href="/store" className="btn-outline">{tr("Visit store")}</Link>
    </div>
    {admin ? <>
      <NewProduct />
      <Inventory/>
      <form className="panel flex flex-wrap items-end gap-4" action={API_URL+store+"/ledger"}>
        <label className="grid gap-2 text-sm font-semibold">{tr("Captured payments · calendar year (IST)")}
          <input name="year" type="number" min={2000} max={9998} required defaultValue={new Date().getFullYear()} className="field" /></label>
        <button className="btn-outline">{tr("Download payment ledger (CSV)")}</button>
      </form>
    </> : <>
      {orders.isPending && <p role="status">{tr("Checking purchases…")}</p>}
      {orders.isError && <p role="alert">{tr(orders.error.message)} <button className="underline" onClick={() => orders.refetch()}>{tr("Retry")}</button></p>}
      {orders.data?.length === 0 && <p className="panel p-6 text-slate-600">{tr("No verified payments yet. Your receipts and downloads will appear here.")}</p>}
      {orders.data?.map(item => <article key={item.product_id} className="panel flex flex-wrap items-center justify-between gap-4 p-6">
        <div>
          <p className="text-sm text-slate-600">{item.mode === "test" && tr("Test payment · ")}{tr(item.school_license ? "School licence" : kinds[item.kind])}</p>
          <h3 className="mt-1 text-lg font-bold">{item.title} · {rupees(item.amount_paise)}</h3>
          <p className="mt-1 break-all text-sm text-slate-600"><LocalDate value={item.paid_at} time /> · {item.payment_id}</p>
        </div>
        <a className="more" href={API_URL+store+"/products/"+item.product_id+"/receipt?lang="+lang}>{tr("Receipt (PDF)")}</a>
        <Access item={item} />
      </article>)}
    </>}
  </section>;
}
