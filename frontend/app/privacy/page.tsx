import { Text } from "@/app/Locale";
import Link from "next/link";

export const metadata = {title:"Privacy notice"};
export default function Privacy() {
  return <main className="wrap max-w-3xl space-y-6 py-14">
    <h1 className="title"><Text>{"Privacy notice"}</Text></h1>
    <p className="sub"><Text>{"Browse exam guides and try the free practice quiz without an account. The quiz runs in your browser. Closing the page clears the attempt."}</Text></p>
    <h2 className="text-xl font-bold"><Text>{"Accounts and consent"}</Text></h2>
    <p className="sub"><Text>{"Registration uses your name, email, mobile number, class and interests. You can provide a state for regional rankings. We check your birth date for guardian consent and discard it after the check. For under-18 accounts we record a parent or guardian email and consent time. A parent or guardian must approve the account and any school or coach sharing."}</Text></p>
    <p className="sub"><Text>{"For accounts registered under 18, the live service emails the registered guardian a separate approval code to connect a school, share exam results or allow coach access for an event. You can stop sharing without a code. In local development without email, these permissions rely on your confirmation."}</Text></p>
    <p className="sub"><Text>{"A session cookie keeps you signed in. Log out on shared devices. When enabled, Cloudflare Turnstile checks registration and login requests, and Resend delivers email including verification codes and receipts."}</Text></p>
    <h2 className="text-xl font-bold"><Text>{"Exams and sports"}</Text></h2>
    <p className="sub"><Text>{"Students who complete a paper can compare scores and ranks without seeing other students’ names or account details. Only you and administrators see your selection status. The displayed criteria determine the shortlist."}</Text></p>
    <p className="sub"><Text>{"We record exam registrations, saved answers, times, scores and ranks. A proctored paper may request camera and fullscreen access and record events such as leaving the test tab. Your school can register you and print documents once you connect. You can separately share best marks and school rank for papers that the connected school registered you for. Turn that sharing off or disconnect under Academics to end school access. You can enable or withdraw sharing of your name, age group and trial result with an assigned coach under Sports. Staff applications store contact and organisation details for verification. Approved coordinators can access private event rosters and confirm attendance."}</Text></p>
    <p className="sub"><Text>{"Keep passes and admit cards private. Anyone with a participation certificate code can verify its exam, date and participant initials. Authorised staff can check athlete codes against entry details."}</Text></p>
    <h2 className="text-xl font-bold"><Text>{"Purchases and records"}</Text></h2>
    <p className="sub"><Text>{"For paid entries Razorpay processes the payment. We keep order and payment references, amounts and access records. Authorised site staff use records to run events, publish results and resolve account issues. Contact the programme coordinator about an error, consent withdrawal or removal request."}</Text></p>
    <Link href="/terms" className="more"><Text>{"Read the terms of use →"}</Text></Link>
  </main>;
}
