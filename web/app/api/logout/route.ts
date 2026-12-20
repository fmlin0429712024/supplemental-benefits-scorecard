import { COOKIE } from "@/lib/auth";

export function POST() {
  return new Response(null, { status: 303, headers: {
    Location: "/login", "Set-Cookie": `${COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0`,
  } });
}
