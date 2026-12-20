// Authentication stub + role-based access. Two questions, kept apart:
//   who is this?        -> currentUser()   (the ONLY thing to swap for real SSO)
//   what may they see?  -> cutReport()     (RBAC, unchanged when SSO arrives)
import { createHash, createHmac, timingSafeEqual } from "node:crypto";
import config from "@/config/users.json";
import type { Report } from "@/lib/report";

export interface User { id: string; name: string; title: string; states: "ALL" | string[] }
type Entry = Omit<User, "id"> & { password_sha256: string };
const USERS = config.users as Record<string, Entry>;

export const COOKIE = "session";
const TTL_SECONDS = 8 * 60 * 60;

function secret(): string {
  const s = process.env.SESSION_SECRET;
  if (s) return s;
  if (process.env.NODE_ENV === "production" && process.env.ALLOW_DEV_SECRET !== "1") throw new Error("SESSION_SECRET not set");
  return "local-dev-only-secret";
}
const sign = (payload: string) => createHmac("sha256", secret()).update(payload).digest("base64url");
const same = (a: string, b: string) => a.length === b.length && timingSafeEqual(Buffer.from(a), Buffer.from(b));

/** Check a username + password on the server. Same answer for unknown user and wrong password. */
export function verifyPassword(username: string, password: string): User | null {
  const id = username.trim().toLowerCase();
  const u = USERS[id];
  const hash = createHash("sha256").update(password).digest("hex");
  if (!u || !same(hash, u.password_sha256)) return null;
  return { id, name: u.name, title: u.title, states: u.states };
}

/** Signed session token: "<user>.<expiry>.<hmac>". Editing any part breaks the signature. */
export function issueToken(userId: string, now = Date.now()): string {
  const payload = `${userId}.${Math.floor(now / 1000) + TTL_SECONDS}`;
  return `${payload}.${sign(payload)}`;
}

/** Who is this? Today: our signed cookie. Tomorrow: the SSO provider's verified identity. */
export function currentUser(token: string | undefined, now = Date.now()): User | null {
  const [id, exp, mac] = (token ?? "").split(".");
  if (!id || !exp || !mac || !same(mac, sign(`${id}.${exp}`)) || Number(exp) * 1000 < now) return null;
  const u = USERS[id];
  return u ? { id, name: u.name, title: u.title, states: u.states } : null;
}

/** RBAC, on the server: the browser only ever receives the states this user may see. */
export function cutReport(report: Report, user: User): Report {
  if (user.states === "ALL") return report;
  const allowed = new Set(user.states);
  return {
    ...report,
    filters: { ...report.filters, markets: report.filters.markets.filter((m) => allowed.has(m)) },
    values: report.values.filter((v) => allowed.has(v.market)),
  };
}
