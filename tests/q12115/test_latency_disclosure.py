"""Unavailable work counters cannot hide timings or become a full PASS."""

from tools.q121_runtime.public15_benchmark import compare


def test_same_intervals_but_no_full_gate_when_actual_work_is_unavailable():
    rows = [dict(arm=arm, repetition=i, status="MEASURED", wall_ns=100+i,
                 rss_before_bytes=1000, rss_after_bytes=1000, peak_rss_bytes=1100,
                 financial_sha256="finance", wfo_lineage_sha256="lineage",
                 contract_sha256="contract", callbacks=0, fills=2, commands=2)
            for i in range(20) for arm in ("B0", "B2")]
    complete = compare(rows, "B0", 20, False, False)
    for row in rows:
        if row["arm"] == "B0":
            row["fills"] = None
    missing = compare(rows, "B0", 20, False, False)
    assert missing["ratio_intervals"] == complete["ratio_intervals"]
    assert missing["gate"] == "INCONCLUSIVE_ACTUAL_COUNTERS_UNAVAILABLE"
    assert missing["latency_rss_only_gate"] == complete["gate"]
    assert missing["counter_parity"]["fills"]["status"] == "UNAVAILABLE"
