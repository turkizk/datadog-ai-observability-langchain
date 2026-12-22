def test_fetch_context_skips_without_credentials(monkeypatch):
    from datadog_client import fetch_context
    monkeypatch.delenv("DD_API_KEY", raising=False)
    monkeypatch.delenv("DD_APP_KEY", raising=False)
    result = fetch_context("sample-service", "/api/test")
    assert result["status"] == "skipped"
    assert result["metric_points"] == []
    assert result["recent_error_logs"] == []

def test_normalizer_uses_eight_second_threshold():
    from alert_utils import normalize_alert
    result = normalize_alert({"title": "test"})
    assert result["threshold_ms"] == 8000
