from evaluation.metrics import latency_summary


def test_latency_percentile_and_empty_case():
    assert latency_summary([10, 20, 30])["p95_ms"] == 30
    assert latency_summary([])["count"] == 0
