import { useText } from "@/app/Locale";
import Link from "next/link";
import { api, API_URL } from "../api";
import { Icon } from "../Icons";

export const store = "/api/v1/commerce";
export const kinds = {
  exam_entry: "Exam entry",
  mock_test_pack: "Mock test pack",
  sports_event_entry: "Sports entry",
  pyq_pdf: "Previous year papers (PDF)",
};
export type Kind = keyof typeof kinds;
export type Product = {
  id: number; title: string; kind: Kind; mode: "live" | "test"; checkout: boolean;
  amount_paise: number; school_amount_paise: number | null;
  event_id: number | null; exam_ids: number[]; contents: string[];
};
type Purchase = Pick<Product, "title" | "kind" | "event_id" | "amount_paise" | "mode"> & {
  product_id: number; payment_id: string; paid_at: string; school_license: boolean;
};
export const purchases = (userId?: number) => ({
  queryKey: ["purchases", userId],
  queryFn: () => api<Purchase[]>(store + "/purchases"),
  enabled: Boolean(userId),
  retry: false,
});
export function rupees(paise: number) {
  return "₹" + (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: paise % 100 ? 2 : 0 });
}
export function Access({ item }: { item: Purchase }) {
  const tr = useText();
  if (item.kind === "pyq_pdf") return <a href={API_URL + store + "/products/" + item.product_id + "/download"} className="btn">
    <Icon name="download" size={16} /> {tr("Download PDF")}
  </a>;
  if (item.event_id) return <Link href={"/sports/" + item.event_id} className="btn">{tr("Open event")}</Link>;
  return <Link href="/dashboard" className="btn">{tr(item.school_license ? "Enrol students" : "Open exams")}</Link>;
}
