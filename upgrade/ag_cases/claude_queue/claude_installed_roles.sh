#!/bin/bash
set -euo pipefail
cd /home/bobby/pool_alpha/quantbt/upgrade/local/causal-portfolio-clock-438
D=.maturin/claude-review-01
Q=.maturin/codex-ag657-protection
id=$1
attempt=$2
[[ $id =~ ^CL(1[4-9][0-9]|[2-9][0-9]{2})$ && $attempt =~ ^(0[1-9]|[1-9][0-9])$ ]] || exit 2
grep -Fq 'người giữ vai trò kiểm định là **Claude**' ../ag-coordination-79-85/REVIEW_OWNER.md || exit 3
plan="$D/tests/$id-$attempt.plan.md"
[[ -s "$plan" ]] || exit 6
launcher="$(dirname "$0")/claude_next.sh"
inputs=("$0" "$D/pins.sha256" "$plan" "$launcher")
file="$D/tests/test_$id.py"
test -f "$file"
r="$D/receipts/$id-$attempt"
mkdir "$r"
df -B1 . >"$r/free-before"
df -i . >"$r/inodes-before"
test "$(df -B1 --output=avail .|tail -1)" -gt 7516192768
test "$(df --output=iavail .|tail -1)" -gt 100000
sha256sum "$file" "${inputs[@]}" >"$r/inputs.sha256"
cp "$file" "$r/test_copy.py"
cp "$plan" "$r/plan_copy.md"
cp "$0" "$r/roles_copy.sh"
cp "$launcher" "$r/launcher_copy.sh"
mkdir "$r/scratch"
export TMPDIR="$PWD/$r/scratch" MPLCONFIGDIR="$PWD/$r/scratch/mpl" NUMBA_CACHE_DIR="$PWD/$r/scratch/numba" HYPOTHESIS_STORAGE_DIRECTORY="$PWD/$r/scratch/hypothesis"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 MPLBACKEND=Agg AUD_CORE=installed AG_CAND_TOOLS_DIR="$PWD"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export AG_ELF=078bb6e2979a64cdfa6b62ce8536ff8d0c99fd800a12dcf459d6d006234e0b49
verify(){
 sha256sum --quiet -c "$D/pins.sha256" "$r/inputs.sha256" "$Q"/receipts/{elf-direct,elf-rebuilt,wheel}.sha256
 cmp "$plan" "$r/plan_copy.md"
 cmp "$0" "$r/roles_copy.sh"
 cmp "$launcher" "$r/launcher_copy.sh"
 cmp "$file" "$r/test_copy.py"
}
verify
result=0
for role in direct rebuilt;do
 (cd "$Q/scratch/$role" && sha256sum --quiet -c "../../receipts/$role/sdk.sha256")
 export AG_ROLE="$role" AG_TRACE_PATH="$PWD/$r/$role.trace.jsonl" AG_WORKLOAD_RECEIPT_PATH="$PWD/$r/$role.json"
 code=0
 /home/bobby/pool_alpha/.venv/bin/python -IB "$Q/run.py" "$file" --junitxml="$r/$role.xml" >"$r/$role.log" 2>&1 || code=$?
 echo "$code" > "$r/$role.exit"
 echo "$role exit=$code"
 tail -1 "$r/$role.log"
 if [ "$code" != 0 ];then result=1;fi
 verify
done
df -B1 . >"$r/free-after"
df -i . >"$r/inodes-after"
exit "$result"
