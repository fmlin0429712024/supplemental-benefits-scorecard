// The report as THIS user may see it (same RBAC cut as the page). Used by the UAT runner.
import { cookies } from "next/headers";
import { COOKIE, currentUser, cutReport } from "@/lib/auth";
import { loadReport } from "@/lib/report";

export const dynamic = "force-dynamic";

export async function GET() {
  const user = currentUser((await cookies()).get(COOKIE)?.value);
  if (!user) return Response.json({ error: "sign in required" }, { status: 401 });
  return Response.json({ user: { name: user.name, title: user.title }, report: cutReport(await loadReport(), user) });
}
