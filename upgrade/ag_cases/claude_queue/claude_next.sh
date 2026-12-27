#!/bin/bash
# Three-digit queue. Share the existing ID and lane locks with Claude.
set -euo pipefail
cd /home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438
D=.maturin/claude-review-01
[[ $# == 3 ]] || exit 2
id=$1
attempt=$2
lane=$3
[[ $id =~ ^CL(1[4-9][0-9]|[2-9][0-9]{2})$ && $attempt =~ ^(0[1-9]|[1-9][0-9])$ ]] || exit 2
[[ $lane == probe || $lane == quick ]] || exit 2
exec 7>>"$D/.id-$id.lock"
flock -n 7 || exit 4
exec 8>>"$D/.lane-$lane.lock"
flock -n 8 || exit 75
grep -Fq 'người giữ vai trò kiểm định là **Claude**' ../ag-coordination-79-85/REVIEW_OWNER.md || exit 3
[[ ! -e "$D/receipts/$id-$attempt" ]] || exit 5
[[ -s "$D/tests/test_$id.py" && -s "$D/tests/$id-$attempt.plan.md" ]] || exit 6
# Retain both locks in this shell until the worker returns. Its status is final.
primus-build --lane "$lane" --wait -- /usr/bin/time -f 'worker_peak_rss_kib=%M elapsed_s=%e' \
  bash "$(dirname "$0")/claude_installed_roles.sh" "$id" "$attempt" 7>&- 8>&-
