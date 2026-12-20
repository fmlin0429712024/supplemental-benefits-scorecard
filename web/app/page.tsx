import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { COOKIE, currentUser, cutReport } from "@/lib/auth";
import { loadReport } from "@/lib/report";
import Scorecard from "./scorecard";

export const dynamic = "force-dynamic"; // read the newest report on every request

export default async function Page() {
  const user = currentUser((await cookies()).get(COOKIE)?.value);   // authentication
  if (!user) redirect("/login");
  const report = cutReport(await loadReport(), user);               // authorization (RBAC), server-side
  return <Scorecard report={report} user={{ name: user.name, title: user.title }} />;
}
