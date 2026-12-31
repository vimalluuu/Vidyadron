"use client";
import { useText } from "@/app/Locale";

import Link from "next/link";
import Script from "next/script";
import { useEffect, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api, session } from "../api";
import { Icon, Illustration } from "../Icons";
import { Access, kinds, Product, purchases, rupees, store } from "./catalog";

type Order = { key: string; order_id: string; amount: number; currency: "INR" };
declare global {
  interface Window {
    Razorpay: new (options: Order & {
      name: string; description: string; handler: () => void;
    }) => { open: () => void };
  }
}

export default function Store() {
  const tr = useText();
  const { data: user } = useQuery(session);
  const products = useQuery({ queryKey: ["products"], queryFn: () => api<Product[]>(store + "/products"), retry: false });
  const [pending, setPending] = useState<{ id: number; until: number }>();
  const [script, setScript] = useState<"loading" | "ready" | "failed">("loading");
  const owned = useQuery({
    ...purchases(user?.id),
    refetchInterval: () => pending && Date.now() < pending.until ? 3000 : false,
  });
  const school = user?.role === "SCHOOL_ADMIN" || user?.role === "COORDINATOR";
  const buyer = school || user?.role === "STUDENT";
  const checkout = useMutation({
    mutationFn: async (product: Product) => {
      const order = await api<Order>(store + "/orders/" + product.id, { method: "POST" });
      new window.Razorpay({
        ...order, name: "Vidyadron", description: product.title,
        handler: () => setPending({ id: product.id, until: Date.now() + 60000 }),
      }).open();
    },
  });
  useEffect(() => {
    if (products.data && location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
  }, [products.data]);

  return <main className="wrap py-12 lg:py-16">
    <div className="flex flex-wrap items-end justify-between gap-6">
      <div>
        <p className="text-sm font-bold text-blue-700">{tr("Digital store")}</p>
        <h1 className="mt-3 text-3xl font-extrabold tracking-tight sm:text-4xl">{tr("Papers, test packs & entries")}</h1>
        <p className="mt-4 max-w-xl text-slate-600">{tr(school
          ? "A school licence covers linked students you register for the listed exams or sports event. Individual purchases remain available to students."
          : "Choose a previous year paper, test pack or competition entry. Your purchases appear in your dashboard after payment is confirmed.")}</p>
      </div>
      {user && <Link href="/dashboard?tab=store" className="btn-outline">{tr(user.role === "ADMIN" ? "Manage products" : "My purchases")} <Icon name="arrow" size={16} /></Link>}
    </div>
    {products.isPending && <p role="status" className="mt-8">{tr("Loading the store…")}</p>}
    {products.isError && <div role="alert" className="mt-8 flex items-center gap-4 text-red-700">{tr("The store is unavailable.")} <button onClick={() => products.refetch()} className="btn-outline">{tr("Try again")}</button></div>}
    {products.data?.length === 0 && <p className="mt-8 font-semibold">{tr("No paid products are currently listed.")}</p>}
    {buyer && products.data?.some(item => item.checkout) &&
      <Script src="https://checkout.razorpay.com/v1/checkout.js" onReady={() => setScript("ready")} onError={() => setScript("failed")} />}
    {script === "failed" && <p role="alert" className="mt-6 text-red-700">{tr("Razorpay could not load. Refresh the page before checking out.")}</p>}
    {owned.isError && <p role="alert" className="mt-6 text-red-700">{tr("Could not check your purchases.")} <button className="underline" onClick={() => owned.refetch()}>{tr("Retry")}</button></p>}
    <div className="mt-6 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
      {products.data?.map(product => {
        const amount = school ? product.school_amount_paise : product.amount_paise;
        const purchase = owned.data?.find(item => item.product_id === product.id);
        return <article key={product.id} id={product.event_id ? "sports-" + product.event_id : undefined} className="panel relative flex flex-col items-start gap-3 scroll-mt-24 p-6">
          {product.exam_ids.map(id => <span key={id} id={"exam-" + id} className="absolute top-0 scroll-mt-24" />)}
          <p className="text-sm font-semibold text-blue-700">{tr(kinds[product.kind])}</p>
          <h2 className="text-xl font-extrabold">{product.title}</h2>
          {product.contents.length > 0 && <p className="text-sm leading-6 text-slate-600">{tr(product.contents.join(" · "))}</p>}
          {product.event_id && <Link href={"/sports/" + product.event_id} className="text-sm font-bold underline">{tr("Check age groups and venue")}</Link>}
          <div className="mt-auto pt-3 text-lg font-bold">
            {amount ? rupees(amount) + (school ? tr(" per school") : "") : tr("Student accounts only")}
          </div>
          {!user && product.school_amount_paise && <p className="text-sm">{tr("School licence ·")} {rupees(product.school_amount_paise)}</p>}
          {purchase ? <Access item={purchase} /> :
            !amount ? null :
            !product.checkout ? <p className="text-sm text-slate-600">{tr("Checkout is temporarily unavailable.")}</p> :
            !user ? <Link href="/login?next=/store" className="btn">{tr("Log in to purchase")}</Link> :
            pending?.id === product.id ? <p role="status" className="text-sm">{tr("Waiting for payment confirmation. Check your purchases before trying again.")}</p> :
            buyer && <button className="btn" disabled={checkout.isPending || script !== "ready" || !owned.isSuccess}
              onClick={() => checkout.mutate(product)}>{tr(product.mode === "test" ? "Test checkout" : "Pay with Razorpay")}</button>}
          {checkout.isError && checkout.variables.id === product.id && <p role="alert" className="text-sm text-red-700">{tr(checkout.error.message)}</p>}
        </article>;
      })}
    </div>
    <aside className="mt-6 flex flex-wrap items-center gap-5 rounded-3xl bg-blue-50 p-6 sm:p-8">
      <Illustration index={1} />
      <div className="flex-1 basis-60">
        <h2 className="text-xl font-extrabold">{tr("Try a free mock test")}</h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">{tr("Practise with a timer and check your answers.")}</p>
      </div>
      <Link href="/mock-tests" className="btn">{tr("Explore mock tests")} <Icon name="arrow" size={17} /></Link>
    </aside>
  </main>;
}
