import { COOKIE, issueToken, verifyPassword } from "@/lib/auth";

// Relative redirects: correct behind Cloud Run's proxy and on localhost alike.
const go = (path: string, cookie?: string) =>
  new Response(null, { status: 303, headers: { Location: path, ...(cookie ? { "Set-Cookie": cookie } : {}) } });

export async function POST(req: Request) {
  const form = await req.formData();
  const user = verifyPassword(String(form.get("username") ?? ""), String(form.get("password") ?? ""));
  if (!user) return go("/login?error=1");  // one message for unknown user and wrong password
  const secure = req.headers.get("x-forwarded-proto") === "https" ? "; Secure" : "";
  return go("/", `${COOKIE}=${issueToken(user.id)}; Path=/; HttpOnly; SameSite=Lax; Max-Age=28800${secure}`);
}
