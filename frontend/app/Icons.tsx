const paths = {
  arrow: "M4 12h16m-7-7 7 7-7 7",
  back: "M20 12H4m7-7-7 7 7 7",
  down: "m6 9 6 6 6-6",
  menu: "M3 6h18M3 12h18M3 18h18",
  close: "M5 5l14 14M5 19 19 5",
  announce: "M3 9h5l10-5v16L8 15H3zM8 9v6m-4 0 1 5h3l-1-5M21 10v4",
  clock: "M21 13a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM12 8v5l3 2M10 1h4",
  search: "M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0ZM16 16l5 5",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  user: "M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21a8 8 0 0 1 16 0",
  book: "M12 6C9 4 6 4 2 4v14c4 0 7 0 10 2 3-2 6-2 10-2V4c-4 0-7 0-10 2Zm0 0v14",
  check: "M4 12l5 5L20 6",
};

export function Icon({ name, size = 19 }: { name: keyof typeof paths; size?: number }) {
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}

export const categories = ["Scholarships", "Olympiads", "Entrance Exams", "Defence", "Govt. Exams", "Sports"];
export const categoryLink = (i: number) => i === 5 ? "/sports" : "/exams?category=" + encodeURIComponent(categories[i]);

export function Illustration({ index }: { index: number }) {
  return <span aria-hidden className="illustration" style={{ backgroundPosition: (index % 3 * 50) + "% " + (index < 3 ? 0 : 100) + "%" }} />;
}
