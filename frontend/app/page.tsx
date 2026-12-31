"use client";
import { useText } from "@/app/Locale";

import Link from "next/link";
import Hero from "./Hero";
import { categories, categoryLink, Icon, Illustration } from "./Icons";
import Card from "./exams/Card";
import { exams } from "./exams/catalog";
import "./home.css";

export default function Home() {
  const tr = useText();
  return <main>
    <Hero />
    <section className="wrap category-section" id="offerings">
      <div className="flex items-center justify-between gap-2">
        <h2 className="section-title">{tr("Explore by category")}</h2>
        <Link className="more" href="/exams">{tr("View all exams")} <Icon name="arrow" size={18}/></Link>
      </div>
      <div className="category-grid">
        {categories.map((name,i) => <Link key={name} href={categoryLink(i)} className={"tone-"+i}>
          <Illustration index={i} />{tr(name)}
        </Link>)}
      </div>
    </section>
    <section className="bg-[#f5f8fd] py-12">
      <div className="wrap">
        <div className="flex flex-wrap items-center justify-between gap-5">
          <h2 className="section-title">{tr("Featured exams")}</h2>
          <form action="/exams" className="flex w-full items-center gap-2 rounded-xl border bg-white pl-4 sm:max-w-sm">
            <input name="q" type="search" className="w-full bg-transparent py-3 text-sm" aria-label={tr("Search exams")} placeholder={tr("Search exams, e.g. NEET or JEE")} />
            <button aria-label={tr("Search")} className="p-3 text-blue-700"><Icon name="search" /></button>
          </form>
        </div>
        <div className="mt-7 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {[0,1,9,12,8,16].map(i => <Card key={i} exam={exams[i]} />)}
        </div>
      </div>
    </section>
    <section className="wrap grid gap-6 py-14 md:grid-cols-2">
      <div className="panel flex flex-col items-start gap-4"><h2 className="text-2xl font-extrabold">{tr("Organising a school exam?")}</h2>
        <p className="sub">{tr("Download forms and class lists, register students in bulk and print their admit cards.")}</p>
        <Link href="/downloads" className="more mt-auto">{tr("Get the school kit")} <Icon name="arrow" /></Link></div>
      <div className="panel flex flex-col items-start gap-4"><h2 className="text-2xl font-extrabold">{tr("Your results and certificates")}</h2>
        <p className="sub">{tr("Check your marks, review your rank and download a verifiable participation certificate.")}</p>
        <Link href="/dashboard#results" className="more mt-auto">{tr("View my results")} <Icon name="arrow" /></Link></div>
    </section>
  </main>;
}
