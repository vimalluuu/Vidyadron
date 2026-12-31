import { Text } from "@/app/Locale";
import Link from "next/link";
import { notFound } from "next/navigation";
import { olympiads } from "../../../exams/catalog";
import { Icon } from "../../../Icons";

type Props = {params: Promise<{subject:string;grade:string}>};
export const generateStaticParams = () => olympiads.flatMap(o => o.levels.map(grade => ({subject:o.slug,grade})));
async function details({params}:Props) {
  const {subject,grade} = await params;
  const item = olympiads.find(o => o.slug === subject && o.levels.includes(grade)) ?? notFound();
  return {item, grade, title: "Class " + grade + " " + item.title};
}
export async function generateMetadata(props:Props) { return {title:(await details(props)).title}; }
export default async function Olympiad(props:Props) {
  const {item,grade,title} = await details(props);
  return <main className="wrap max-w-4xl py-14">
    <script type="application/ld+json" dangerouslySetInnerHTML={{__html:JSON.stringify({"@context":"https://schema.org","@type":"LearningResource", name:title, educationalLevel:grade, description:item.focus})}}/>
    <Link href={"/exams/"+item.slug} className="more"><Icon name="back"/> <Text>{"All classes"}</Text></Link>
    <h1 className="title mt-8"><Text>Class</Text> {grade} <Text>{item.title}</Text></h1>
    <p className="sub mt-5"><Text>{item.focus}</Text><Text>{". Start with your class"}</Text> {grade} <Text>{"textbook and practise one topic at a time."}</Text></p>
    <p className="sub mt-4"><Text>{"Check your dashboard for published papers. Schools can also register a class for an offline exam."}</Text></p>
    <div className="mt-7 flex flex-wrap gap-3"><Link className="btn" href="/dashboard"><Text>{"Available exams"}</Text></Link><Link className="btn-outline" href="/downloads"><Text>{"School kit"}</Text></Link></div>
  </main>;
}
