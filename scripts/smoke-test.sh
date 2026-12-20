#!/usr/bin/env bash
# Post-deploy smoke test: proves the live gate on a fresh synthetic week.
#   4 sources land -> no manifest, no claim, no run
#   5th lands      -> manifest + claim, exactly one pipeline run, report in presentation/
# Usage: scripts/smoke-test.sh ENV REGION BUCKET     (needs gcloud, gsutil, pipeline[gcs] installed)
set -euo pipefail
ENV=$1; REGION=$2; BUCKET=$3
JOB=scorecard-pipeline-${ENV}
SET=smoke-$(date -u +%Y%m%d-%H%M%S)      # its own delivery name; real weeks are never touched
export DATA_ROOT=gs://${BUCKET}
fail() { echo "SMOKE FAIL: $*" >&2; exit 1; }
count() { gcloud run jobs executions list --job "$JOB" --region "$REGION" --format 'value(name)' | wc -l; }
land() { python -c "import sys; from scorecard.synth import generate; from scorecard.worker.storage import from_env; \
generate(from_env('$DATA_ROOT'), '$SET', systems=sys.argv[1:])" "$@"; }

BEFORE=$(count)
echo "Set $SET: landing 4 of 5 sources"
land eligibility card_processor card_service_desk rewards
sleep 45
gsutil -q stat "$DATA_ROOT/raw/$SET/_CLAIMED" 2>/dev/null && fail "claimed with only 4 sources"
[ "$(count)" -eq "$BEFORE" ] || fail "a run started with only 4 sources"

echo "Landing the 5th source"
land contact_center
for _ in $(seq 30); do gsutil -q stat "$DATA_ROOT/raw/$SET/_CLAIMED" 2>/dev/null && break; sleep 10; done
gsutil -q stat "$DATA_ROOT/raw/$SET/manifest.yaml" || fail "no manifest after 5 sources"
gsutil -q stat "$DATA_ROOT/raw/$SET/_CLAIMED"      || fail "gate never claimed the set"

for _ in $(seq 60); do gsutil -q stat "$DATA_ROOT/presentation/$SET/report.json" 2>/dev/null && break; sleep 10; done
gsutil -q stat "$DATA_ROOT/presentation/$SET/report.json" || fail "no report for $SET"
RUNS=$(( $(count) - BEFORE ))
[ "$RUNS" -eq 1 ] || fail "expected exactly 1 run, got $RUNS"
echo "SMOKE PASS: $SET -> 1 run, report in presentation/$SET/"
