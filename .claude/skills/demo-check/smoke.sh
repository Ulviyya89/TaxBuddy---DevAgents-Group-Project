#!/usr/bin/env bash
# Pre-demo smoke check against a running TaxBuddy (./scripts/dev). RESETS the local
# profile and loads the synthetic demo data. Usage: smoke.sh [api base, default
# http://localhost:8000]. Exit 0 = every check passed.
set -uo pipefail
API=${1:-http://localhost:8000}
fails=0
pass() { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; fails=$((fails + 1)); }
json() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)" 2>/dev/null; }
check() { [ "$2" = "$3" ] && pass "$1 ($2)" || fail "$1: expected $3, got ${2:-nothing}"; }

echo "TaxBuddy smoke check against $API"
check "health" "$(curl -s "$API/health" | json 'd["status"]')" ok
status=$(curl -s "$API/status")
check "database is PostgreSQL" "$(echo "$status" | json 'd["database"]')" postgresql
check "LLM reachable" "$(echo "$status" | json 'd["llm"]["reachable"]')" True
check "classifier trained" "$(echo "$status" | json 'd["classifier"] is not None')" True

curl -s -X POST "$API/demo/reset" >/dev/null
check "demo seed imports December (11 rows)" "$(curl -s -X POST "$API/demo/seed" | json 'd["imported"]')" 11
check "demo profile" "$(curl -s "$API/profile" | json 'd["display_name"]')" Alex
account=$(curl -s "$API/accounts" | json '[a["id"] for a in d if a["kind"]=="chequing"][0]')
report=$(curl -s -F "account_id=$account" -F "file=@data/demo/december.csv;type=text/csv" "$API/transactions/import")
check "re-import skips duplicates" "$(echo "$report" | json 'd["imported"]')" 0
check "review queue has the 2 unfamiliar merchants" \
  "$(curl -s "$API/transactions?needs_review=true" | json 'd["total"]')" 2
check "alerts generated" "$(curl -s "$API/dashboard" | json 'd["alerts"]["unread"] >= 3')" True

ask() { curl -s -X POST "$API/agent/ask" -H 'Content-Type: application/json' -d "{\"question\": \"$1\"}"; }
r=$(ask "How much did I spend on groceries in November 2026?")
check "Ask Buddy picks spending_summary" "$(echo "$r" | json 'd["tool"]["name"]')" spending_summary
check "grocery total is 50.00 (QA sample)" "$(echo "$r" | json '"50.00" in d["answer"]')" True
r=$(ask "What can I claim on line 32300 for tuition?")
check "tax answer cites an official source" "$(echo "$r" | json 'd["status"] == "answered" and len(d["sources"]) > 0')" True
r=$(ask "What are the tax rebate rules in Maple Moon County?")
check "QA-15 no-match: no rule, no citation" "$(echo "$r" | json 'd["status"] != "answered" and not d["sources"]')" True

[ "$fails" -eq 0 ] && echo "All checks passed." || echo "$fails check(s) failed."
exit "$fails"
