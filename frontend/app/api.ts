import type { Language } from "./exams/languages";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export type User = {
  id: number; full_name: string; email: string;
  role: "STUDENT" | "SCHOOL_ADMIN" | "COORDINATOR" | "COACH_ACADEMY" | "ADMIN";
};

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (typeof options.body === "string" && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const response = await fetch(API_URL + path, { ...options, headers, credentials: "include" });
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}));
    const message = Array.isArray(detail) ? detail[0]?.msg : detail;
    throw new ApiError(typeof message === "string" ? message.replace(/^Value error, /, "") : "Request failed. Please try again.", response.status);
  }
  return response.status === 204 ? undefined as T : response.json();
}

export const session = {
  queryKey: ["me"], queryFn: () => api<User>("/api/v1/auth/me"), retry: false, staleTime: 30000,
};

export type Notice = {text:string; href:string; label:string; banner:string; practice_banner:string; sports_banner:string};
export type Publication = {
  archived?:boolean; replaces?:number|null; id:number; language: Language | null; kind:string; title:string; description:string; published:boolean;
  exam_info?:{state:string; levels:string[]; category:number} | null;
};
export const publications = "/api/v1/publications";
export const attachment = (p:Publication) => API_URL + publications + "/" + p.id + "/file";
export const publicationQuery = (lang:Language) => ({
  queryKey:["publications",lang], queryFn:()=>api<Publication[]>(publications+"?lang="+lang), staleTime:60000, retry:false,
});

export const defaultAnnouncement = "Student and school registrations are open";
export const noticeQuery = (lang:Language) => ({
  queryKey: ["notice",lang], queryFn: () => api<Partial<Notice>>("/api/v1/notice?lang="+lang), staleTime: 60000, retry: false,
});
