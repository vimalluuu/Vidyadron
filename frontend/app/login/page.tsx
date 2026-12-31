import Account from "../Account";

export const metadata = { title: "Login" };
export default async function Login({searchParams}: {searchParams: Promise<{next?:string}>}) {
  return <Account login next={(await searchParams).next} />;
}
