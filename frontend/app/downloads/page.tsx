import { Text } from "@/app/Locale";
import { SchoolDocuments } from "../Resources";
import Link from "next/link";
import { Icon } from "../Icons";

export const metadata = {title:"School kit & downloads"};
const documents = [
  ["brochure","Programme brochure","How to connect students, conduct exams and publish results."],
  ["poster","Notice board poster","Add your exam date, venue, class and registration deadline."],
  ["registration","Registration form","Collect a signed request before enrolling a student."],
  ["students","Student list","Add one linked student email per row. Keep the header in place."],
  ["marks","Offline marks sheet","For administrators. Enter email, score and number of wrong answers."],
];

export default function Downloads() {
  return <main className="wrap py-12">
    <div className="rounded-3xl bg-blue-50 p-7 md:p-11">
      <p className="kicker"><Text>{"For schools & coordinators"}</Text></p>
      <h1 className="title mt-3"><Text>{"School registration kit"}</Text></h1>
      <p className="sub mt-4 max-w-2xl"><Text>{"Register your school and share your dashboard code with students. Once they connect their accounts, upload a class list to the exam and print their admit cards."}</Text></p>
      <div className="mt-7 flex flex-wrap gap-3"><Link className="btn" href="/register?type=school"><Text>{"Register a school"}</Text> <Icon name="arrow"/></Link><Link className="btn-outline" href="/dashboard"><Text>{"Open dashboard"}</Text></Link></div>
    </div>
    <h2 className="section-title mb-6 mt-10"><Text>{"Forms & templates"}</Text></h2>
    <SchoolDocuments documents={documents}/>
    <p className="sub mt-7 text-sm"><Text>{"Keep class lists, marks and signed forms private. Use your school’s authorised account for uploads. Both CSV and single-sheet Excel (.xlsx) files accept up to 1,000 students and 2 MB. Use plain values without formulas."}</Text></p>
  </main>;
}
