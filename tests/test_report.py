"""Offline tests on a trimmed real PageSpeed Insights answer (tests/psi_sample.json)."""
import json
import os

import pagespeed_weekly as pw

SAMPLE = json.load(open(os.path.join(os.path.dirname(__file__), "psi_sample.json")))


def test_row_reads_scores_and_lab_metrics():
    r = pw.row("/athlete", "mobile", SAMPLE)
    assert isinstance(r["performance"], int) and 0 <= r["performance"] <= 100
    assert r["tbt_ms"] > 1000          # the sample page blocks the main thread
    assert r["field_verdict"] == ""    # no field data for this page
    assert set(r) == set(pw.FIELDS)


def test_costs_use_lighthouse_13_metric_savings():
    costs = {}
    pw.add_costs(costs, "/athlete", "mobile", SAMPLE)
    assert costs["mainthread-work-breakdown"]["ms"] > 0   # metricSavings.TBT, no overallSavingsMs
    assert "www.youtube.com" in costs["bootup-time"]["hosts"]
    assert "total-blocking-time" not in costs             # a metric, not a fix


def test_top_fixes_sum_over_runs_and_rank():
    costs = {}
    for page in ("/a", "/b"):
        pw.add_costs(costs, page, "mobile", SAMPLE)
    fixes = pw.top_fixes(costs)
    assert len(fixes) == 3
    assert "2 runs" in fixes[0] and "pages: /a, /b" in fixes[0]


def test_csv_header_is_stable():
    assert pw.FIELDS[:3] == ["page", "device", "performance"]
