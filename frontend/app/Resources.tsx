"use client";
import { useLanguage, useText } from "@/app/Locale";

import { useQuery } from "@tanstack/react-query";
import { API_URL, attachment, publicationQuery } from "./api";
import { Icon } from "./Icons";

export function SchoolDocuments({documents}:{documents:string[][]}) {
  const lang = useLanguage();
  const tr = useText();
  const feed = useQuery(publicationQuery(lang));
  const kits = documents.map(([kind,title,description],i)=>{
    const custom = feed.data?.find(p=>p.kind===kind);
    return {title:custom?.title || tr(title), description:custom?.description || tr(description),
      url:custom?attachment(custom):API_URL+"/api/v1/kits/"+kind+"?lang="+lang, format:i<3?"PDF":"CSV"};
  });
  for (const item of feed.data ?? []) if (item.kind==="document") {
    kits.push({title:item.title,description:item.description,url:attachment(item),format:"PDF"});
  }
  return <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
    {kits.map(({title,description,url,format})=><article key={url} className="panel flex flex-col gap-3 break-words">
      <h3 className="text-xl font-extrabold">{title}</h3><p className="sub text-sm">{description}</p>
      <a href={url} className="more mt-auto justify-start pt-3"><Icon name="download"/>{tr("Download")} {format}</a>
    </article>)}
  </div>;
}

export function Community() {
  const lang = useLanguage();
  const tr = useText();
  const feed = useQuery(publicationQuery(lang));
  return <div id="community" className="mt-10 scroll-mt-24 space-y-8">
    <section className="rounded-3xl bg-blue-50 p-7 sm:p-10">
      <h2 className="section-title">{tr("Programmes & community")}</h2>
      <p className="sub mt-4 max-w-3xl">{tr("Our priorities include teacher workshops, guidance camps, rural sports trials, girls’ education, tree planting, health awareness and skills for employment. We publish approved programmes and local contacts here.")}</p>
    </section>
    {feed.error && <p role="alert">{tr("Community updates are unavailable.")} <button className="more" onClick={()=>feed.refetch()}>{tr("Retry")}</button></p>}
    {[["announcement","Announcements"],["programme","Current programmes"],["branch","Branch offices"],["gallery","Photo gallery"]].map(([kind,heading])=>{
      const items = feed.data?.filter(p=>p.kind===kind);
      return !!items?.length && <section key={kind}>
        <h2 className="section-title mb-5">{tr(heading)}</h2>
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">{items.map(item=>
          <article key={item.id} id={"item-"+item.id} className="panel scroll-mt-24 space-y-3 break-words">
            {kind==="gallery" && <img loading="lazy" alt={item.title} className="aspect-[4/3] w-full rounded-xl object-cover" src={attachment(item)} />}
            <h3 className="text-lg font-extrabold">{item.title}</h3>
            <p className="sub whitespace-pre-line text-sm">{item.description}</p>
          </article>)}</div>
      </section>;
    })}
  </div>;
}
