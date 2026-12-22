from alert_utils import normalize_alert, fingerprint

def test_normalize_adds_generic_defaults():
    result = normalize_alert({"threshold_ms": 8000})
    assert result["service"] == "sample-service"
    assert result["window"] == "last 5 minutes"
    assert result["threshold_ms"] == 8000

def test_fingerprint_is_stable():
    a = normalize_alert({"title": "latency"})
    b = normalize_alert({"title": "latency"})
    assert fingerprint(a) == fingerprint(b)

def test_fingerprint_changes_with_observation():
    a = normalize_alert({"observed_count": 1})
    b = normalize_alert({"observed_count": 2})
    assert fingerprint(a) != fingerprint(b)
