import { api } from "../api";

export type SportsEvent = {
  id: number; sport: string; title: string; venue: string; event_date: string;
  categories: string[]; age_groups: string[]; amount_paise: number | null;
  archived:boolean; demo: boolean; accepting: boolean; is_open: boolean; school_amount_paise: number | null;
};

export const sportsPath = "/api/v1/sports";
export const getEvents = () => api<SportsEvent[]>(sportsPath + "/events", { cache: "no-store" });

export function eventDate(event: SportsEvent) {
  return new Date(event.event_date).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

export function eventFee(event: SportsEvent) {
  return event.amount_paise ? "₹" + (event.amount_paise / 100).toLocaleString("en-IN") : "Free";
}
