"""Profile unchanged public controls against an explicitly pinned source arm."""
import argparse
import contextlib
import cProfile
import io
import json
import os
from pathlib import Path
import pstats
import runpy
import sys

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-15/attempt-001"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",choices=("B0","B1","B2"),required=True)
    arm = parser.parse_args().source
    current = str(ROOT/"src")
    sys.path[:] = [p for p in sys.path if p!=current]
    if arm!="B0":
        sys.path.insert(0,str(LANE/"scratch"/("native-import-v2" if arm=="B2" else "native-import")))
        sys.path.insert(0,str(LANE/"scratch/source-b1/src") if arm=="B1" else current)
    namespace = runpy.run_path(str(ROOT/"tools/q121_runtime/probe.py"))
    stream = io.StringIO()
    sys.stdin = io.StringIO("".join(json.dumps(dict(workload=name))+"\n" for name in
        ("generic_callback","numeric_every_bar","static_commands")))
    profiler = cProfile.Profile()
    with contextlib.redirect_stdout(stream):
        profiler.runcall(namespace["worker"],arm)
    rows = [json.loads(line) for line in stream.getvalue().splitlines()]
    expected = "/site-packages/quantbt/" if arm=="B0" else ("/scratch/source-b1/src/quantbt/" if arm=="B1" else "/src/quantbt/")
    if expected not in rows[0]["core_import"]:
        raise ValueError("profile arm import mismatch")
    calls = []
    for (path,line,name),(primitive,total,self_time,cumulative,_callers) in pstats.Stats(profiler).stats.items():
        if "quantbt" in path or "numpy" in path or "tobytes" in name:
            calls.append(dict(path=path,line=line,name=name,primitive_calls=primitive,total_calls=total,
                self_seconds=self_time,cumulative_seconds=cumulative))
    result = dict(schema="quantbt.q12115.profile.v1",arm=arm,rows=rows,
        hotspots=sorted(calls,key=lambda x:x["cumulative_seconds"],reverse=True)[:80],
        scope="INSTRUMENTED_FIXED_CONTROLS_NOT_PERFORMANCE_GATE",numeric_threads=os.environ.get("OMP_NUM_THREADS"))
    with (LANE/f"profile-{arm}.json").open("x") as out:
        json.dump(result,out,sort_keys=True,indent=2,allow_nan=False)
        out.write("\n")
    print(json.dumps(dict(status="PASS_PROFILE_CAPTURE",arm=arm,identities=rows[0],controls=len(rows)-1)))


if __name__=="__main__":
    main()
