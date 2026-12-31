import {useState} from "react";
import { LocalDate, useText } from "@/app/Locale";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../api";

type Application = {archived:boolean;history:{admin:number;at:string;active?:boolean;archived?:boolean}[];id:number; name:string; organization:string; email:string; mobile:string;
  role:string; active:boolean; reviewed_at:string|null};
const endpoint = "/api/v1/auth/staff";

export default function Staff() {
  const tr = useText();
  const [filter,setFilter]=useState("");
  const people = useQuery({queryKey:["staff"],queryFn:()=>api<Application[]>(endpoint)});
  const review = useMutation({
    mutationFn:({id,active,archived}:{id:number;active?:boolean;archived?:boolean})=>archived!==undefined?api(endpoint+"/"+id+"?archived="+archived,{method:"PATCH"}):api(endpoint+"/"+id+"?active="+active+"&verified="+active,{method:"PUT"}),
    onSuccess:()=>people.refetch(),
  });
  return <section className="grid gap-5">
    <h2 className="section-title">{tr("Staff applications")}</h2>
    <p className="sub">{tr("Verify identity, contact ownership and organisational authority independently. Coordinators can view event rosters and check in athletes. Coaches see only consenting athletes assigned to them.")}</p>
    {people.isPending && <p>{tr("Loading applications…")}</p>}
    {people.error && <p role="alert">{tr(people.error.message)}</p>}
    {people.data?.length===0 && <p className="panel">{tr("No staff applications yet.")}</p>}
    <select className="field sm:max-w-xs" aria-label={tr("Application status")} value={filter} onChange={e=>setFilter(e.target.value)}>
      <option value="">{tr("All applications")}</option>
      {["Active","Inactive","Awaiting review","Archived"].map(v=><option key={v} value={v}>{tr(v)}</option>)}
    </select>
    {people.data?.filter(p=>!filter || filter===(p.archived?"Archived":p.active?"Active":p.reviewed_at?"Inactive":"Awaiting review")).map(p=><article className="panel space-y-3 break-words text-sm" key={p.id}>
      <p className="kicker">{tr(p.role==="COORDINATOR"?"Coordinator":"Coach or academy")} · {tr(p.archived?"Archived":p.active?"Active":p.reviewed_at?"Inactive":"Awaiting review")}</p>
      <h3 className="text-lg font-bold">{p.name} · {p.organization}</h3>
      <p>{p.email} · {p.mobile}</p>
      {!!p.history?.length && <details><summary className="cursor-pointer font-bold">{tr("Review history")}</summary>
        {p.history.map(h=><p key={h.at}><LocalDate value={h.at} time/> · {tr(h.archived!==undefined?h.archived?"Archived":"Restored":h.active?"Active":"Inactive")} · {tr("Administrator")} #{h.admin}</p>)}
      </details>}
      <div className="flex flex-wrap gap-3">
        {!p.active && p.reviewed_at && <button className="more" disabled={review.isPending} onClick={()=>review.mutate({id:p.id,archived:!p.archived})}>{tr(p.archived?"Restore":"Archive")}</button>}
        {!p.archived && !p.active && <form className="flex flex-wrap items-center gap-3" onSubmit={e=>{e.preventDefault();review.mutate({id:p.id,active:true});}}>
          <label><input type="checkbox" required /> {tr("I verified the applicant and their role.")}</label>
          <button disabled={review.isPending} className="btn">{tr("Approve access")}</button>
        </form>}
        {(p.active || !p.reviewed_at) && <button className="btn-outline" disabled={review.isPending} onClick={()=>{
          if (window.confirm(tr("Keep ")+p.name+tr(" signed out and disable staff access?"))) review.mutate({id:p.id,active:false});
        }}>{tr(p.active?"Suspend access":"Decline")}</button>}
      </div>
      {review.variables?.id===p.id && review.error && <p role="alert" className="text-red-700">{tr(review.error.message)}</p>}
    </article>)}
  </section>;
}
