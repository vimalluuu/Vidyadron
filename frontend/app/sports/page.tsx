import { LocalDate, Text } from "@/app/Locale";
import Link from "next/link";
import { eventFee, getEvents } from "./events";

export const metadata = {
  title: "Sports trials",
  description: "Explore in-person trials, register online, and download your athlete pass.",
};

export default async function SportsPage() {
  const events = await getEvents().catch(() => null);
  return <main className="mx-auto max-w-7xl px-6 py-10">
    <section className="relative isolate flex items-center justify-between overflow-hidden rounded-3xl bg-[#11274b] p-7 text-white md:p-12">
      <div>
        <p className="text-xs font-bold uppercase tracking-[.18em] text-amber-300"><Text>{"Sports & talent"}</Text></p>
        <h1 className="mt-3 text-4xl font-extrabold tracking-tight text-white md:text-5xl"><Text>{"Find a sports trial"}</Text></h1>
        <p className="mt-4 max-w-lg leading-7 text-blue-100"><Text>{"Register online, bring your QR pass to the venue and check your results after the trial."}</Text></p>
        <Link className="mt-6 inline-block font-bold underline underline-offset-4" href="/dashboard?tab=sports"><Text>{"My passes & results →"}</Text></Link>
      </div>
      <div aria-hidden className="absolute -right-12 -z-10 hidden h-[380px] w-[460px] -rotate-[25deg] rounded-full border-[32px] border-blue-500/20 ring-[38px] ring-blue-500/10 md:block" />
      <div aria-hidden className="hidden aspect-square w-64 shrink-0 bg-right-bottom bg-no-repeat md:block" style={{ backgroundImage: "url('/categories.webp')", backgroundSize: "300% 200%" }} />
    </section>

    <section className="my-10">
      <h2 className="text-2xl font-extrabold"><Text>{"Events & registration"}</Text></h2>
      {!events ? <p role="alert" className="mt-4"><Text>{"We couldn’t load the event calendar."}</Text> <a className="underline" href="/sports"><Text>{"Try again"}</Text></a></p>
        : !events.length ? <p className="mt-4 text-slate-600"><Text>{"No events have been announced."}</Text></p>
        : <>
          {events.every(e => e.demo) && <p className="mt-2 text-slate-600"><Text>{"No live trials are scheduled. Explore the registration process with a demo event."}</Text></p>}
          <div className="mt-6 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {events.map(event => <Link key={event.id} href={`/sports/${event.id}`}
              className="panel group flex flex-col gap-4 transition hover:-translate-y-1 hover:shadow-lg">
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm font-bold">
                <time dateTime={event.event_date} className="text-[#2356df]"><LocalDate value={event.event_date} /></time>
                <span className="rounded-full bg-slate-100 px-3 py-1 text-xs text-slate-700"><Text>{!event.is_open ? "Closed" : event.demo ? "Demo" : "Open"}</Text></span>
              </div>
              <div>
                <h3 className="text-xl font-extrabold group-hover:text-[#2356df]"><Text>{event.title}</Text></h3>
                <p className="mt-2 text-sm leading-6 text-slate-600"><Text>{event.venue}</Text></p>
                <p className="mt-2 text-sm leading-6"><Text>{event.categories.join(" · ")}</Text></p>
              </div>
              <div className="mt-auto flex items-center justify-between border-t border-slate-100 pt-4 text-sm font-bold">
                <span><Text>{eventFee(event)}</Text></span><span className="text-[#2356df]"><Text>{"View event →"}</Text></span>
              </div>
            </Link>)}
          </div>
        </>}
    </section>
    <p className="text-sm leading-6 text-slate-600"><Text>{"Trials take place in person. Bring a printed or mobile pass to check in. Athletes can choose to share results with a verified coach for guidance."}</Text></p>
  </main>;
}
