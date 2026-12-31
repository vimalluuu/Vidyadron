import { Text } from "@/app/Locale";
import Link from "next/link";

export const metadata = {title:"Terms of use"};
export default function Terms() {
  return <main className="wrap max-w-3xl space-y-6 py-14">
    <h1 className="title"><Text>{"Terms of use"}</Text></h1>
    <h2 className="text-xl font-bold"><Text>{"Directory and participation"}</Text></h2>
    <p className="sub"><Text>{"The directory provides study guidance. Verify current eligibility, deadlines and application procedures with the organising body. Creating an account does not register you for an external examination. Demo activities are for practice only."}</Text></p>
    <p className="sub"><Text>{"Use accurate information and keep your account private. Students under 18 need parent or guardian permission. School representatives must have authority to enrol students and protect their information."}</Text></p>
    <h2 className="text-xl font-bold"><Text>{"Fair play"}</Text></h2>
    <p className="sub"><Text>{"Complete assessed papers independently and follow the instructions shown before starting. Respect other participants and venue safety rules. Report an error or concern to your coordinator. Selection for sports development is based on merit."}</Text></p>
    <h2 className="text-xl font-bold"><Text>{"Digital materials and certificates"}</Text></h2>
    <p className="sub"><Text>{"Check the product, price and school or individual access details before paying. Access follows payment confirmation. Do not resell papers, distribute private documents or alter certificates. A participation certificate records a platform activity and has no status as a government qualification."}</Text></p>
    <Link href="/privacy" className="more"><Text>{"Read the privacy notice →"}</Text></Link>
  </main>;
}
