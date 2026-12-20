#!/usr/bin/env bash
# Web security test (CI): sign-in and RBAC against a running server.
# Usage: scripts/web-auth-test.sh [BASE_URL]   (default http://localhost:3000)
set -euo pipefail
BASE=${1:-http://localhost:3000}
fail() { echo "AUTH FAIL: $*" >&2; exit 1; }
jar=$(mktemp)

code=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "$BASE/")
[[ $code == 307*"/login" ]] || fail "anonymous user not sent to /login (got $code)"

loc() { curl -s -o /dev/null -D - "$@" | tr -d '\r' | sed -n 's/^[Ll]ocation: //p'; }
loc=$(loc -d username=eric -d password=wrong "$BASE/api/login")
[[ $loc == "/login?error=1" ]] || fail "wrong password accepted"
loc=$(loc -d username=nobody -d password=12345 "$BASE/api/login")
[[ $loc == "/login?error=1" ]] || fail "unknown user accepted"

curl -s -c "$jar" -o /dev/null -d username=eric -d password=12345 "$BASE/api/login"
page=$(curl -s -b "$jar" "$BASE/")
grep -q "Texas Manager" <<<"$page" || fail "eric not signed in"
grep -q '\\"market\\":\\"TX\\"' <<<"$page" || fail "eric gets no Texas data"
for s in ALL AZ CA FL IL; do
  grep -q "\\\\\"market\\\\\":\\\\\"$s\\\\\"" <<<"$page" && fail "eric's page data contains $s"
done

tampered=$(sed 's/\teric\./\tdavid./' "$jar") ; echo "$tampered" > "$jar"
code=$(curl -s -o /dev/null -w '%{http_code}' -b "$jar" "$BASE/")
[ "$code" = 307 ] || fail "edited cookie (eric -> david) was accepted"

curl -s -c "$jar" -o /dev/null -d username=david -d password=12345 "$BASE/api/login"
page=$(curl -s -b "$jar" "$BASE/")
for s in ALL AZ CA FL IL TX; do
  grep -q "\\\\\"market\\\\\":\\\\\"$s\\\\\"" <<<"$page" || fail "david's page data is missing $s"
done
echo "AUTH PASS: login, wrong password, tampered cookie, Eric = TX only, David = all"
