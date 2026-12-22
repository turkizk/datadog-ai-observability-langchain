"""Small Datadog API client for optional metric and log enrichment."""
import os
import time
import requests

class DatadogAPIError(RuntimeError):
    pass

def _config():
    site = os.getenv("DD_SITE", "datadoghq.com").strip()
    api_key = os.getenv("DD_API_KEY", "").strip()
    app_key = os.getenv("DD_APP_KEY", "").strip()
    return site, api_key, app_key

def fetch_context(service: str, resource: str) -> dict:
    """Fetch only configured, read-only Datadog context for the recent alert window."""
    site, api_key, app_key = _config()
    if not (site and api_key and app_key):
        return {"status": "skipped", "reason": "Datadog API credentials are not configured.",
                "metric_points": [], "recent_error_logs": []}

    headers = {"DD-API-KEY": api_key, "DD-APPLICATION-KEY": app_key}
    now = int(time.time())
    start = now - int(os.getenv("DD_CONTEXT_LOOKBACK_SECONDS", "300"))
    result = {"status": "ok", "metric_points": [], "recent_error_logs": []}
    errors = []

    metric_query = os.getenv("DD_METRIC_QUERY", "").strip()
    if metric_query:
        try:
            response = requests.get(
                f"https://api.{site}/api/v1/query",
                headers=headers,
                params={"from": start, "to": now, "query": metric_query},
                timeout=10,
            )
            response.raise_for_status()
            body = response.json()
            for series in body.get("series", [])[:5]:
                points = series.get("pointlist", [])[-6:]
                result["metric_points"].append({
                    "metric": series.get("metric"),
                    "scope": series.get("scope"),
                    "points": points,
                })
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"metrics: {type(exc).__name__}")

    logs_query = os.getenv("DD_LOGS_QUERY", "").strip()
    if not logs_query and service and service != "sample-service":
        logs_query = f"service:{service} status:error"
    if logs_query:
        try:
            response = requests.post(
                f"https://api.{site}/api/v2/logs/events/search",
                headers={**headers, "Content-Type": "application/json"},
                json={
                    "filter": {
                        "from": start * 1000,
                        "to": now * 1000,
                        "query": logs_query,
                    },
                    "page": {"limit": 5},
                    "sort": "-timestamp",
                },
                timeout=10,
            )
            response.raise_for_status()
            body = response.json()
            for item in body.get("data", [])[:5]:
                attrs = item.get("attributes", {})
                result["recent_error_logs"].append({
                    "timestamp": attrs.get("timestamp"),
                    "message": str(attrs.get("message", ""))[:1200],
                    "service": attrs.get("service"),
                    "status": attrs.get("status"),
                })
        except (requests.RequestException, ValueError) as exc:
            errors.append(f"logs: {type(exc).__name__}")

    if errors:
        result["warnings"] = errors
        if not result["metric_points"] and not result["recent_error_logs"]:
            result["status"] = "partial"
    return result
