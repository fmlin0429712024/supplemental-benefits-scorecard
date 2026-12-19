#!/usr/bin/env bash
# Remove every billable leftover in a GCP project: Spanner (backups, schedules, instances),
# Compute Engine VMs, disks and static IPs, Cloud Run services and jobs.
# Usage: bash gcp-cleanup.sh PROJECT_ID          (dry run: lists only)
#        bash gcp-cleanup.sh PROJECT_ID --apply  (deletes; permanent)
set -uo pipefail
P=${1:?project id}; APPLY=${2:-}
g() { gcloud --project "$P" --quiet "$@"; }
run() { echo "+ $*"; [[ $APPLY == --apply ]] && "$@"; }

echo "== Spanner"
for i in $(g spanner instances list --format='value(name.basename())'); do
  for d in $(g spanner databases list --instance "$i" --format='value(name.basename())'); do
    for s in $(g spanner backup-schedules list --instance "$i" --database "$d" --format='value(name.basename())' 2>/dev/null); do
      run g spanner backup-schedules delete "$s" --instance "$i" --database "$d"
    done
  done
  for b in $(g spanner backups list --instance "$i" --format='value(name.basename())'); do
    run g spanner backups delete "$b" --instance "$i"
  done
  run g spanner instances delete "$i"
done

echo "== Compute VMs"
g compute instances list --format='value(name,zone.basename())' | while read -r n z; do
  run g compute instances delete "$n" --zone "$z" --delete-disks=all
done
echo "== Leftover disks"
g compute disks list --format='value(name,zone.basename())' | while read -r n z; do
  run g compute disks delete "$n" --zone "$z"
done
echo "== Static IPs"
g compute addresses list --format='value(name,region.basename())' | while read -r n r; do
  if [[ -n $r ]]; then run g compute addresses delete "$n" --region "$r"; else run g compute addresses delete "$n" --global; fi
done
echo "== Cloud Run"
g run services list --format='value(metadata.name,region)' 2>/dev/null | while read -r n r; do
  run g run services delete "$n" --region "$r"; done
g run jobs list --format='value(metadata.name,region)' 2>/dev/null | while read -r n r; do
  run g run jobs delete "$n" --region "$r"; done
echo "== done ($([[ $APPLY == --apply ]] && echo applied || echo dry run))"
