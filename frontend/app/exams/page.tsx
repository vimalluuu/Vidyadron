import { Text } from "../Locale";
import { Suspense } from "react";
import Directory from "./Directory";

export const metadata = { title: "Exam & scholarship directory" };
export default function Exams() {
  return <main className="bg-[#f5f8fd]">
    <div className="wrap py-12">
      <Suspense fallback={<h1 className="title"><Text>{"Exam directory"}</Text></h1>}><Directory /></Suspense>
    </div>
  </main>;
}
