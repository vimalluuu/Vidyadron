import Account from "../Account";

export const metadata = { title: "Register" };
export default async function Register({searchParams}: {searchParams: Promise<{next?:string; type?:string}>}) {
  const {next,type} = await searchParams;
  return <Account next={next} type={type}/>;
}
