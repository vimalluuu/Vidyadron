import { useText } from "@/app/Locale";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, attachment, publications, type Publication } from "../api";
import { categories } from "../Icons";
import { languages } from "../exams/languages";
import { grades } from "../exams/catalog";

const kinds = {
  announcement:"Announcement", programme:"Community programme", branch:"Branch office", gallery:"Gallery photo",
  state_exam:"State exam notice",
  document:"School resource", brochure:"School brochure", registration:"Registration form", poster:"School poster",
  exams_banner:"Exam banner image", practice_banner:"Practice banner image", sports_banner:"Sports banner image",
};

export default function Publications() {
  const tr = useText();
  const [kind,setKind] = useState("announcement");
  const [editing,edit]=useState<Publication>();
  const [search,setSearch]=useState("");
  const [filter,setFilter]=useState("");
  const photo = kind==="gallery" || kind.endsWith("_banner");
  const pdf = ["document","brochure","poster","registration","state_exam"].includes(kind);
  const options = useQuery({queryKey:["auth-options"],queryFn:()=>api<{states:string[]}>("/api/v1/auth/options"),enabled:kind==="state_exam"});
  const cache = useQueryClient();
  const items = useQuery({queryKey:["publications","manage"],queryFn:()=>api<Publication[]>(publications+"/manage")});
  const visible=items.data?.filter(item=>(!filter || filter===(item.archived?"Archived":item.published?"Visible":"Hidden")) &&
    [item.title,item.description,tr(kinds[item.kind as keyof typeof kinds])].join(" ").toLowerCase().includes(search.trim().toLowerCase()));
  const change = useMutation({
    mutationFn:(value:Publication | FormData | number)=> typeof value==="number"?api(publications+"/"+value,{method:"DELETE"}):value instanceof FormData
      ? api(publications,{method:"POST",body:value})
      : api(publications+"/"+value.id+"?published="+!value.published,{method:"PUT"}),
    onSuccess:()=>cache.invalidateQueries({queryKey:["publications"]}),
  });
  return <section className="panel space-y-5 text-sm">
    <h2 className="section-title">{tr("Publish resources")}</h2>
    <p className="sub">{tr("Announcements appear on the homepage. Programmes, branch offices and photos appear on About Us. The newest visible banner or kit replacement takes precedence.")}</p>
    <form id="resource-editor" key={editing?.id??0} className="grid gap-4 font-semibold" onSubmit={async e=>{
      e.preventDefault();
      const form=e.currentTarget;
      const data=new FormData(form);
      if(editing){
        data.set("kind",editing.kind);
        data.set("replaces",String(editing.id));
        const file=data.get("file");
        if(file instanceof File && !file.name)data.delete("file");
      }
      try { await change.mutateAsync(data); form.reset(); edit(undefined);setKind("announcement"); }
      catch { return; }
    }}>
      <label>{tr("Publication language")}<select className="field" name="language" defaultValue={editing?.language??""}>
        <option value="">{tr("All languages")}</option>
        {Object.entries(languages).map(([key,title])=><option key={key} lang={key} value={key}>{title}</option>)}
      </select></label>
      <label>{tr("Publish as")} <select className="field" name="kind" disabled={!!editing} value={kind} onChange={e=>{setKind(e.target.value);change.reset();}}>
        {Object.entries(kinds).map(([key,title])=><option value={key} key={key}>{tr(title)}</option>)}
      </select></label>
      <label>{tr("Title")}<input className="field" name="title" defaultValue={editing?.title} minLength={2} maxLength={100} required /></label>
      {kind==="state_exam" && <>
        <label>{tr("State or union territory")}<select name="state" className="field" required key={options.data?"loaded":"loading"} defaultValue={editing?.exam_info?.state??""}>
          <option disabled value="">{tr("Choose a state")}</option>{options.data?.states.map(state=><option key={state} value={state}>{tr(state)}</option>)}
        </select></label>
        {options.error && <p role="alert">{tr("Couldn’t load the list of states.")} <button type="button" className="more" onClick={()=>options.refetch()}>{tr("Retry")}</button></p>}
        <label>{tr("Category")}<select name="category" defaultValue={editing?.exam_info?.category} className="field">{categories.slice(0,5).map((name,i)=><option value={i} key={name}>{tr(name)}</option>)}</select></label>
        <fieldset><legend className="mb-2">{tr("Preparation classes")}</legend>
          <div className="flex flex-wrap gap-3">{grades.slice(3).map(g=><label key={g}><input type="checkbox" name="grades" value={g} defaultChecked={editing?.exam_info?.levels.includes(g)}/> {tr(g)}</label>)}</div>
        </fieldset>
        <p className="sub">{tr("Include the organiser and issue date. Upload the approved notice and hide it when it expires.")}</p>
      </>}
      <label>{tr(kind==="branch"?"Public address and office contact":"Description")}<textarea className="field" name="description" defaultValue={editing?.description} required={kind==="state_exam" || (!photo&&!pdf)} maxLength={500}/></label>
      {(photo||pdf) && <label>{tr(photo?"Photo (JPG, PNG or WebP)":"PDF document")} {tr("· 5 MB maximum")}
        <input key={kind} className="field" type="file" name="file" accept={photo?".jpg,.jpeg,.png,.webp":".pdf"} required={!editing} /></label>}
      <label className="flex items-start gap-2 font-medium leading-6"><input name="authorised" type="checkbox" className="mt-1" required/>
        {tr("I have permission to publish this material, including consent for any identifiable people. It contains no private records.")}</label>
      <button className="btn justify-self-start" disabled={change.isPending}>{tr(editing?"Publish replacement":"Publish resource")}</button>
      {editing && <button type="button" className="more" onClick={()=>{edit(undefined);setKind("announcement");change.reset();}}>{tr("Cancel")}</button>}
    </form>
    {change.isSuccess && <p role="status" className="text-emerald-700">{tr("Website updated.")}</p>}
    {(change.error || items.error) && <p role="alert" className="text-red-700">{tr((change.error || items.error)?.message)}</p>}
    <h3 className="section-title">{tr("Resource library")}</h3>
    <div className="grid gap-2 sm:grid-cols-2">
      <input className="field" type="search" aria-label={tr("Search resources")} placeholder={tr("Search resources")} value={search} onChange={e=>setSearch(e.target.value)}/>
      <select className="field" value={filter} aria-label={tr("Visibility")} onChange={e=>setFilter(e.target.value)}>
        <option value="">{tr("All resources")}</option>
        {["Visible","Hidden","Archived"].map(v=><option value={v} key={v}>{tr(v)}</option>)}
      </select>
    </div>
    {items.isPending && <p role="status">{tr("Loading resources…")}</p>}
    {visible?.length===0 && <p className="sub">{tr(items.data?.length?"No matches.":"No resources published yet.")}</p>}
    {visible?.map(item=><article className="space-y-2 break-words border-t pt-3" key={item.id}>
      <p className="sub">#{item.id} · {tr(kinds[item.kind as keyof typeof kinds])} · {item.language ? languages[item.language] : tr("All languages")} · {tr(item.archived?"Archived":item.published?"Visible":"Hidden")}</p>
      <strong>{item.title}</strong>
      {item.replaces && <p>{tr("Replaces")} #{item.replaces}</p>}
      {item.description && <p className="whitespace-pre-line">{item.description}</p>}
      <div className="flex flex-wrap gap-4">
        {item.published && !["announcement","branch","programme"].includes(item.kind) && <a className="more" href={attachment(item)} target="_blank" rel="noreferrer">{tr("Preview file")}</a>}
        {!item.archived && <button className="more" disabled={change.isPending} onClick={()=>{edit(item);setKind(item.kind);change.reset();document.getElementById("resource-editor")?.scrollIntoView();}}>{tr("Edit")}</button>}
        <button disabled={change.isPending} className="more" onClick={()=>change.mutate(item)}>{tr(item.published?"Hide":"Republish")}</button>
        {!item.archived && <button disabled={change.isPending} className="more" onClick={()=>{if(confirm(tr("Move this resource to the archive?")))change.mutate(item.id);}}>{tr("Archive")}</button>}
      </div>
    </article>)}
  </section>;
}
