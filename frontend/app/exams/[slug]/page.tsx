import { Text } from "@/app/Locale";
import Link from "next/link";
import { Suspense } from "react";
import Guidance from "../Guidance";
import { notFound } from "next/navigation";
import { categories, categoryLink, Icon, Illustration } from "../../Icons";
import { exams, classRange, olympiads } from "../catalog";

type Props = { params: Promise<{slug: string}> };
export const generateStaticParams = () => exams.map(({slug}) => ({slug}));
async function guide(props: Props) {
  const {slug} = await props.params;
  return exams.find(exam => exam.slug === slug) ?? notFound();
}
export async function generateMetadata(props: Props) {
  const exam = await guide(props);
  return {title: exam.title + " preparation", description: exam.focus};
}

export default async function ExamPage(props: Props) {
  const exam = await guide(props);
  const subject = olympiads.find(item => item.slug === exam.slug);
  return <main className="bg-[#f5f8fd] py-12">
    <script type="application/ld+json" dangerouslySetInnerHTML={{__html:JSON.stringify({
      "@context":"https://schema.org", "@type":"LearningResource", name: exam.title, description:exam.focus, educationalLevel:exam.levels,
    })}} />
    <div className="wrap max-w-4xl">
      <Link href={categoryLink(exam.category)} className="more"><Icon name="back"/> <Text>{categories[exam.category]}</Text></Link>
      <div className="panel mt-6 sm:p-10">
        <Illustration index={exam.category}/>
        <h1 className="title mt-6"><Text>{exam.title}</Text></h1>
        <p className="sub mt-3 text-lg"><Text>{exam.name}</Text></p>
        <Suspense fallback={<><p className="mt-4">{classRange(exam)}</p><p className="sub mt-4">{exam.focus}</p></>}>
          <Guidance exam={exam}/>
        </Suspense>
        {subject && <div className="mt-5 flex flex-wrap gap-2">{exam.levels.map(g => <Link className="btn-outline" key={g} href={"/olympiads/" + exam.slug + "/" + g}><Text>{"Class"}</Text> <Text>{g}</Text></Link>)}</div>}
        <div className="mt-8 flex flex-wrap gap-3 border-t pt-6">
          <Link href="/mock-tests" className="btn"><Text>{"Try free practice"}</Text> <Icon name="arrow"/></Link>
          <Link href="/store" className="btn-outline"><Text>{"Papers & test packs"}</Text></Link>
        </div>
      </div>
    </div>
  </main>;
}
