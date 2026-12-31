import { LocalDate, Text } from "@/app/Locale";
import Link from "next/link";
import { notFound } from "next/navigation";
import { eventDate, eventFee, getEvents } from "../events";
import Registration from "./Registration";

type Props = { params: Promise<{ eventId: string }> };

async function findEvent({ params }: Props) {
  const { eventId } = await params;
  const events = await getEvents().catch(() => null);
  if (!events) return null;
  return events.find(event => String(event.id) === eventId) ?? notFound();
}

export async function generateMetadata(props: Props) {
  const event = await findEvent(props);
  return event ? {
    title: event.title,
    description: [event.sport, event.venue, eventDate(event), ...event.categories].join(" · "),
    robots: event.demo ? { index: false } : undefined,
  } : {};
}

export default async function EventPage(props: Props) {
  const event = await findEvent(props);
  if (!event) return <main className="mx-auto max-w-7xl p-10"><Text>{"This event is unavailable."}</Text> <Link className="underline" href="/sports"><Text>{"View all trials"}</Text></Link></main>;
  const details = [
    ["Date", event.event_date], ["Venue", event.venue], ["Categories", event.categories.join(" · ")],
    ["Age groups", event.age_groups.join(" · ")], ["Entry fee", eventFee(event)],
  ];
  return <main className="mx-auto max-w-7xl px-6 py-10">
    {!event.demo && <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify({
      "@context": "https://schema.org", "@type": "SportsEvent", name: event.title, sport: event.sport,
      startDate: event.event_date, location: { "@type": "Place", name: event.venue },
      eventAttendanceMode: "https://schema.org/OfflineEventAttendanceMode",
    }).replace(/</g, "\\u003c") }} />}
    <Link className="font-bold text-[#2356df]" href="/sports"><Text>{"← All sports trials"}</Text></Link>
    <div className="mt-8 grid gap-8 md:grid-cols-[1fr_minmax(340px,.9fr)]">
      <section className="min-w-0">
        <p className="text-xs font-bold uppercase tracking-[.15em] text-[#2356df]"><Text>{event.sport}</Text> <Text>{"· In person"}</Text></p>
        <h1 className="my-4 break-words text-4xl font-extrabold tracking-tight"><Text>{event.title}</Text></h1>
        {event.demo && <p className="rounded-xl bg-amber-50 p-4 text-sm text-amber-900"><Text>{"This is a demonstration. The date and venue are examples. Demo passes cannot be used for admission."}</Text></p>}
        <dl className="mt-5 divide-y divide-slate-100">{details.map(([label, value]) =>
          <div key={label} className="grid gap-2 py-4 sm:grid-cols-[8rem_1fr]">
            <dt className="font-semibold text-slate-500"><Text>{label}</Text></dt><dd className="break-words font-bold">{label === "Date" ? <LocalDate value={value}/> : <Text>{value}</Text>}</dd>
          </div>)}</dl>
      </section>
      <section className="panel self-start">
        <h2 className="mb-5 text-2xl font-extrabold"><Text>{event.is_open ? "Athlete registration" : "Registration closed"}</Text></h2>
        {event.is_open ? <Registration event={event} /> : <Link href="/dashboard?tab=sports" className="btn-outline"><Text>{"View my passes"}</Text></Link>}
      </section>
    </div>
  </main>;
}
