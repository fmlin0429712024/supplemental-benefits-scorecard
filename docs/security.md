# Security

Two questions, kept apart. Swap the first without touching the second.

| Question | Answered by | Where |
|---|---|---|
| **Who is this?** (authentication) | Sign-in stub: username + password → signed session cookie | `web/lib/auth.ts` · `currentUser()` |
| **What may they see?** (authorization, RBAC) | Role map: user → states | `web/config/users.json` · `cutReport()` |

## Demo users

| User | Role | Sees | Password |
|---|---|---|---|
| `david` | National Manager | National + all states | `12345` |
| `eric` | Texas Manager | Texas only | `12345` |

The passwords are published on purpose: this is a **stub standing in for company SSO**.
The access rules are real.

## One report, cut per request

```mermaid
flowchart LR
  P["Pipeline<br/>(service account)"] --> R[("report.json<br/>all states")]
  U["Browser<br/>David / Eric"] -- "cookie" --> W["Web server"]
  R --> W
  W -- "1 who? currentUser()<br/>2 cut: cutReport()" --> U
```

- The pipeline is unchanged: it writes **one** report with every state.
- Two kinds of identity: the **service account** (a machine) reads the bucket; the **user** (a person) decides what slice is sent.
- Users never reach the bucket. The static `report.html` stays in the private bucket; it is not served.

## Textbook rules applied

| Rule | How |
|---|---|
| Check passwords on the server | `/api/login` compares hashes in constant time |
| Don't reveal which part was wrong | One message: *"Incorrect username or password."* |
| Sessions can't be forged | Cookie = `user.expiry.HMAC`; key in Secret Manager; `HttpOnly`, `SameSite=Lax`, `Secure` on HTTPS, 8 h expiry |
| Filter on the server, not in the browser | Eric's page data contains **only** TX; National is not sent |
| Secrets stay out of code and state | Terraform declares `scorecard-session-key`; CD adds a random value once |

## Proven in CI
`scripts/web-auth-test.sh` runs on every PR against the built app:
anonymous → `/login`; wrong password and unknown user rejected; an edited cookie (eric → david) rejected;
Eric's page data has TX only; David's has every state.

## Going to production (SSO)
Replace the body of `currentUser()` with the identity your SSO / IAP verifies, and map that identity to a role in `users.json` (or a directory group). `cutReport()` and everything after it stay the same.
