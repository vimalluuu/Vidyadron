"use client";
import { useLanguage, useText } from "@/app/Locale";

import Image from "next/image";
import Link from "next/link";
import { useState } from "react";
import { Icon } from "./Icons";
import { useQuery } from "@tanstack/react-query";
import { attachment, noticeQuery, publicationQuery } from "./api";

const slides = [
  {
    line: "Find your exam.", start: "Fuel your ", end: "future.",
    text: "Discover scholarships, prepare for competitive exams and showcase your sports talent, all in one place.",
    action: "Explore Exams", link: "/exams",
  },
  {
    line: "Practise today.", start: "Grow ", end: "stronger.",
    text: "Take a timed practice test, review every answer and see where to focus your next study session.",
    action: "Try Free Practice", link: "/mock-tests",
  },
  {
    line: "Love the game?", start: "Find your ", end: "trial.",
    text: "Choose your sport and age group, register online and bring your athlete pass to the ground.",
    action: "Explore Sports", link: "/sports",
  },
];

export default function Hero() {
  const lang = useLanguage();
  const tr = useText();
  const [slide, setSlide] = useState(0);
  const notice = useQuery(noticeQuery(lang));
  const media = useQuery(publicationQuery(lang));
  const picture = media.data?.find(p=>p.kind===["exams_banner","practice_banner","sports_banner"][slide]);
  const copy = [notice.data?.banner,notice.data?.practice_banner,notice.data?.sports_banner];
  const {line,start,end,text,action,link} = slides[slide];
  return <section className="hero" aria-label={tr("Highlights")}>
    <div className="wrap">
      <div className="hero-copy">
        <div aria-live="polite">
          <h1>{tr(line)}<br/><span>{tr(start)}<span className="underline-brush">{tr(end)}
            <svg aria-hidden viewBox="0 0 232 18" preserveAspectRatio="none"><path fill="#ffbe20" d="M3 12C50 1 122-2 182 3c19 1 34 3 47 8 4 2 2 5-2 4-58-8-162-5-219 2-8 1-11-3-5-5Z"/></svg>
          </span></span></h1>
          <p>{copy[slide] || tr(text)}</p>
        </div>
        <div className="hero-actions">
          <Link href={link} className="btn">{tr(action)} <Icon name="arrow" size={20} /></Link>
          {slide === 0 ? <Link className="btn-outline" href="/mock-tests"><Icon name="clock" />{tr("Try a Mock Test")}</Link>
          : <Link className="btn-outline" href={slide === 1 ? "/store" : "/dashboard?tab=sports"}>{tr(slide === 1 ? "View Test Packs" : "My Entries")}</Link>}
        </div>
        <div className="slide-dots">{slides.map((item,i) => <button key={item.line} aria-label={tr("Show ") + tr(item.action)} aria-pressed={slide === i} onClick={() => setSlide(i)} />)}</div>
      </div>
      <div className="hero-art" aria-hidden>
        <svg className="doodles" viewBox="0 0 700 500" fill="none" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="357" cy="328" r="260" fill="#ffcf48"/>
          <g stroke="#729cf4" strokeWidth="2" strokeDasharray="6 8">
            <path d="M-18 269c47-4 90-98 37-88-42 8 17 78 63 1 20-35-1-64 34-92"/>
            <path d="M566 300C708 246 697 425 628 381s74-65 99 49"/>
          </g>
          <g stroke="#2457d6" strokeWidth="3">
            <path fill="#fff" d="m75 64 86-30-32 77-16-31-38-16Z"/><path fill="#99baff" d="m113 80 48-46-57 41-5 23 17-12Z"/><path d="m99 98 14-18"/>
            <path d="m582 140 34-27 58 9-37 31-55-13Zm13 5 7 23q23 7 46-12l-4-9m17-14 6 21m-2 12 2-12 7 9Z"/>
          </g>
          <path stroke="white" strokeWidth="3" strokeDasharray="7 9" d="M112 376c7-144 88-270 257-286M471 107q97 35 125 157" />
          <g stroke="#ffad13" strokeWidth="5"><path d="m258 62-10-23m29 17 4-31m14 36 14-16"/></g>
          <g fill="#2c66e5"><path d="M48 301q2 17 18 19-16 2-18 19-3-17-19-19 16-2 19-19ZM636 225q2 11 13 13-11 2-13 14-3-12-14-14 11-2 14-13Z"/></g>
          <path fill="#ffb61d" d="M538 24q3 18 19 20-16 3-19 20-2-17-19-20 17-2 19-20Z"/>
        </svg>
        {picture ? <img className="custom-banner" src={attachment(picture)} alt="" /> :
          <Image src="/students.webp" alt="" width={1254} height={1254} preload unoptimized />}
      </div>
    </div>
  </section>;
}
