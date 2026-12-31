import { Text } from "@/app/Locale";
import { Community } from "../Resources";
import Link from "next/link";
import { Illustration, Icon } from "../Icons";

export const metadata = {title:"About Vidyadron"};
const areas = [
  [0,"Education","Help students find scholarships and prepare for exams. Work with teachers and schools on study workshops, digital literacy and access to learning materials.","Explore exams","/exams"],
  [5,"Sports","Create opportunities for girls and boys in rural and urban communities. Identify talent through fair trials and connect athletes with verified coaches.","Find trials","/sports"],
  [2,"Community","Support girls’ education, skill development, health awareness and environmental projects. Make activities accessible to people with disabilities and families with limited means.","Resources for schools","/downloads"],
] as const;

export default function About() {
  return <main className="wrap py-12">
    <div className="rounded-3xl bg-[#10274e] p-8 text-white md:p-14">
      <p className="kicker text-amber-300"><Text>{"About Vidyadron"}</Text></p>
      <h1 className="title mt-4 max-w-3xl"><Text>{"Equal opportunities in the classroom and on the field"}</Text></h1>
      <p className="mt-6 max-w-2xl leading-8 text-blue-100"><Text>{"Our work starts in Kopargaon, Maharashtra. We want students across India to have access to guidance and a chance to demonstrate what they can do, regardless of where they live, their background or their ability to pay."}</Text></p>
    </div>
    <div className="mt-8 grid gap-5 lg:grid-cols-3">
      {areas.map(([index,title,description,label,href])=><section className="panel flex flex-col items-start gap-4" key={title}>
        <Illustration index={index}/><h2 className="text-2xl font-extrabold"><Text>{title}</Text></h2>
        <p className="sub"><Text>{description}</Text></p><Link className="more mt-auto pt-2" href={href}><Text>{label}</Text><Icon name="arrow"/></Link>
      </section>)}
    </div>
    <Community />
    <section className="my-10 max-w-3xl">
      <h2 className="section-title"><Text>{"Fairness and accountability"}</Text></h2>
      <p className="sub mt-4"><Text>{"Our guiding principles are equal access, impartial assessment, safe participation and transparent use of funds. We keep the scholarship directory free to browse. Students control their connection to a school, and sharing trial results with a coach requires permission."}</Text></p>
      <p className="sub mt-4"><Text>{"Vidyadron participation certificates document platform activities only. They do not confer a recognised degree, admission, recruitment or scholarship award."}</Text></p>
      <Link className="more mt-5" href="/privacy"><Text>{"How student data is used"}</Text> <Icon name="arrow"/></Link>
    </section>
  </main>;
}
