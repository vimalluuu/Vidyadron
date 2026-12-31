"use client";
import { LanguagePicker, useLanguage, useText } from "@/app/Locale";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, useEffect, useRef } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, defaultAnnouncement, session, noticeQuery, publicationQuery } from "./api";
import { categories, categoryLink, Icon } from "./Icons";


function Logo() {
  const tr = useText();
  return <Link href="/" className="logo" aria-label={tr("Vidyadron")}><img src="/icon.svg" alt="" width="42" height="42" />{tr("Vidya")}<span>{tr("dron")}</span></Link>;
}

const links = [["Home", "/"], ["Exams", "/exams"], ["Mock Tests", "/mock-tests"], ["Sports", "/sports"], ["For Schools", "/downloads"], ["About Us", "/about"]];
const footer = [
  ["Discover", ["Exam directory", "/exams"], ["Mock tests", "/mock-tests"], ["Sports trials", "/sports"], ["Digital store", "/store"]],
  ["Resources", ["School kits", "/downloads"], ["My results", "/dashboard#results"], ["Verify certificate", "/verify"], ["Event check-in", "/sports/check-in"]],
  ["Vidyadron", ["About us", "/about"], ["Programmes & gallery", "/about#community"], ["Privacy", "/privacy"], ["Terms of use", "/terms"]],
] as const;

export default function Site({ children }: { children: React.ReactNode }) {
  const tr = useText();
  const lang = useLanguage();
  const path = usePathname();
  const [menu, setMenu] = useState(false);
  const [exams, setExams] = useState(false);
  const header = useRef<HTMLElement>(null);
  const client = useQueryClient();
  const runner = path.startsWith("/exam/");
  const { data: user } = useQuery({ ...session, enabled: !runner });
  const notice = useQuery({ ...noticeQuery(lang), enabled: path === "/" });
  const feed = useQuery({...publicationQuery(lang),enabled:path==="/"});
  const [index,setIndex] = useState(0);
  const updates = feed.data?.filter(p=>p.kind==="announcement") ?? [];
  const update = updates[index-1];
  const [logoutError, setLogoutError] = useState(false);
  function close() { setMenu(false); setExams(false); }
  useEffect(() => {
    function outside(e: PointerEvent) { if (!header.current?.contains(e.target as Node)) close(); }
    function onKey(e: KeyboardEvent) { if (e.key === "Escape") close(); }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("pointerdown", outside); document.removeEventListener("keydown", onKey); };
  }, []);
  if (runner) return children;
  async function logout() {
    try {
      await api("/api/v1/auth/logout", { method: "POST" });
      client.clear();
      window.location.replace("/");
    } catch { setLogoutError(true); }
  }
  return <>
    <a href="#content" className="sr-only focus:not-sr-only">{tr("Skip to content")}</a>
    {path === "/" && <div className="notice"><Icon name="announce" size={18} />
      <span aria-live="polite" className="break-words">{update?.title || notice.data?.text || tr(defaultAnnouncement)}</span>
      {updates.length>0 && <button aria-label={tr("Next announcement")} className="shrink-0 font-bold" onClick={()=>setIndex((index+1)%(updates.length+1))}>{index+1}/{updates.length+1} ›</button>}
      {update ? <Link href={"/about#item-"+update.id}>{tr("Read more")} <Icon name="arrow" size={16}/></Link> :
      <Link href={notice.data?.href || (user ? "/dashboard" : "/register")}>{notice.data?.label || tr(user ? "Dashboard" : "Register now")} <Icon name="arrow" size={16} /></Link>}
    </div>}
    <header ref={header} className="site-head" onClick={e => { if ((e.target as HTMLElement).closest("a")) close(); }}>
      <div className="wrap flex items-center justify-between gap-4">
        <Logo />
        <nav id="nav" aria-label={tr("Main")} className={menu ? "open" : ""}>
          {links.map(([title, href]) => <div className="nav-item" key={href}>
            <Link href={href} aria-current={path === href ? "page" : undefined}>{tr(title)}</Link>
            {href === "/exams" && <>
              <button aria-label={tr("Exam categories")} aria-expanded={exams} onClick={() => setExams(!exams)} className="p-1"><Icon name="down" size={15} /></button>
              {exams && <div className="dropdown panel">
                {categories.slice(0,5).map((category, index) => <Link key={category} href={categoryLink(index)}>{tr(category)}</Link>)}
                <Link href="/store">{tr("Papers & test packs")}</Link>
              </div>}
            </>}
          </div>)}
          {user ? <>
            <Link className="min-[511px]:hidden py-3" href="/dashboard">{tr("Dashboard")}</Link>
            <button className="lg:hidden py-3 text-left" onClick={logout}>{tr("Log out")}</button>
          </> : <>
            <Link className="min-[366px]:hidden py-3" href="/login">{tr("Login")}</Link>
            <Link className="min-[511px]:hidden py-3" href="/register">{tr("Register")}</Link>
          </>}
        </nav>
        <div className="account">
          <LanguagePicker />
          <Link className="mobile-login btn min-[511px]:hidden" href={user?"/dashboard":"/login"}>{tr(user?"Dashboard":"Login")}</Link>
          {user ? <>
            <Link href="/dashboard" className="btn"><Icon name="user" size={16} />{tr("Dashboard")}</Link>
            <button className="hidden lg:block" onClick={logout}>{tr("Log out")}</button>
          </> : <><Link href="/login" className="login-link">{tr("Login")}</Link><Link href="/register" className="btn">{tr("Register")} <Icon name="arrow" size={17}/></Link></>}
          <button className="lg:hidden p-1" onClick={() => { setMenu(!menu); setExams(false); }} aria-label={tr("Navigation")} aria-controls="nav" aria-expanded={menu}><Icon name={menu ? "close" : "menu"} size={23} /></button>
        </div>
      </div>
      {logoutError && <p role="alert" className="text-center text-red-700">{tr("Couldn’t log out. Please try again.")}</p>}
    </header>
    <div id="content">{children}</div>
    <footer className="site-foot">
      <div className="wrap grid gap-10 sm:grid-cols-3 lg:grid-cols-[2fr_1fr_1fr_1fr]">
        <div className="sm:col-span-3 lg:col-span-1"><Logo /><p className="mt-4 max-w-xs text-sm leading-6">{tr("At/Post Gandhinagar, Taluka Kopargaon,")}<br/>{tr("District Ahilyanagar, Maharashtra 423601")}</p></div>
        {footer.map(([name,...items]) => <div className="grid content-start gap-3 text-sm" key={name}><b className="mb-1 text-base">{tr(name)}</b>{items.map(([text, href]) => <Link key={href} href={href}>{tr(text)}</Link>)}</div>)}
      </div>
      <div className="wrap mt-10 border-t border-slate-200 pt-6 text-xs">{tr("© 2026 Vidyadron. Participation certificates record platform activity only.")}</div>
    </footer>
  </>;
}
