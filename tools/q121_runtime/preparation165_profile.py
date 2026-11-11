"""Four matched synthetic cells plus actual function attribution, zero finance."""
import cProfile
import hashlib
import pstats
import statistics
import sys
import time

from .campaign164_store import json_bytes, write_file
from .limited165.synthetic import ROOT, consume, historical_view, tape
from .limited165.view import ReferenceView


def execute(output, monitoring_guard):
    rows, baseline, cells = tape(), historical_view(), []
    def legacy(frame, event, arg):
        if event != "call": return
        code = frame.f_code
        file, name = code.co_filename, code.co_name
        if file.startswith(str(ROOT / "src/quantbt")) and (
                name in {"simulate", "run_financial_replay", "native_financial_module", "execute", "restore"}
                or name.startswith("_engine_")
                or name == "__init__" and type(frame.f_locals.get("self")).__name__ == "QuantBTEndpoint"):
            raise RuntimeError("ACCOUNT_OR_ENDPOINT_EXECUTION_FORBIDDEN")
    for view_name, view in (("historical", baseline), ("indexed", ReferenceView)):
        for mode in ("historical_all_calls", "monitoring"):
            samples, expected = [], None
            for repetition in range(4):
                prior = sys.getprofile()
                if mode == "historical_all_calls":
                    sys.setprofile(legacy)
                    monitoring_guard.close()
                start = time.perf_counter()
                try:
                    result = consume(view, rows)
                finally:
                    elapsed = time.perf_counter() - start
                    if mode == "historical_all_calls": monitoring_guard.install()
                    sys.setprofile(prior)
                signature = hashlib.sha256(repr(result).encode()).hexdigest()
                if expected is not None and signature != expected:
                    raise ValueError("MATCHED_SYNTHETIC_OUTPUT_CHANGED")
                expected = signature
                if repetition: samples.append(elapsed)
            cells.append(dict(view=view_name, guard=mode, repeats_seconds=samples,
                median_seconds=statistics.median(samples), output_sha256=expected))
    if len({cell["output_sha256"] for cell in cells}) != 1:
        raise ValueError("FOUR_CELL_PARITY_REQUIRED")
    write_file(output, "matched-cells.json", json_bytes(cells))
    attributions = {}
    for label, view in (("historical", baseline), ("indexed", ReferenceView)):
        profiler = cProfile.Profile()
        profiler.runcall(consume, view, rows)
        profiler.dump_stats(str(output / (label + ".pstats")))
        stats = pstats.Stats(profiler)
        rows_stats = [dict(file=file, line=line, function=fn, primitive_calls=row[0], calls=row[1],
                          self_seconds=row[2], cumulative_seconds=row[3])
                      for (file, line, fn), row in stats.stats.items()]
        attributions[label] = sorted(rows_stats, key=lambda r: r["cumulative_seconds"], reverse=True)[:30]
    result = dict(status="PASS_SYNTHETIC_PREPARATION_ONLY", rows=128, opening_levels_per_side=400,
        repeats=3, warmups_per_cell=1, cells=cells, cprofile_rows=128, attribution=attributions,
        native_or_financial_calls=0, real_source_reads=0,
        legacy_cell="EXACT_OLD_PREDICATE_NO_COUNTER_NO_SIMULTANEOUS_MONITORING",
        claim="DESCRIPTIVE_MATCHED_SYNTHETIC_GUARD_AND_VIEW_COST_NOT_NATIVE_OR_FULL_SOURCE_SPEEDUP")
    write_file(output, "profile-result.json", json_bytes(result))
    return result
