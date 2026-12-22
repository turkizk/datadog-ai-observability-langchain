import hashlib
import json


def normalize_alert(data: dict) -> dict:
    defaults = {
        "title": "APM p95 latency threshold exceeded",
        "service": "sample-service",
        "resource": "/api/sample-operation",
        "window": "last 5 minutes",
        "threshold_ms": 8000,
        "observed_count": 1,
        "p95_ms": None,
        "max_duration_ms": None,
        "avg_duration_ms": None,
        "error_rate_percent": None,
        "trace_summaries": [],
        "error_samples": [],
        "monitor_url": None,
        "alert_id": None,
        "datadog_context": {},
    }
    result = {**defaults, **data}
    result["trace_summaries"] = [str(x)[:2000] for x in result.get("trace_summaries", [])[:10]]
    result["error_samples"] = [str(x)[:1000] for x in result.get("error_samples", [])[:10]]
    return result


def fingerprint(data: dict) -> str:
    serialized = json.dumps(data, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
