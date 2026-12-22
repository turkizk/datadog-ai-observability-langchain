import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from analyzer import analyze_alert
from alert_cache import get_cached_analysis, save_cached_analysis
from alert_utils import normalize_alert
from usage_store import record_usage, usage_summary
from slack_notifier import send_slack_summary
from datadog_client import fetch_context

load_dotenv()

app = FastAPI(
    title="Datadog AI Observability",
    description="LangChain-powered analysis for Datadog APM latency alerts.",
    version="2.0.0",
)

class AnalyzeRequest(BaseModel):
    title: str = "APM latency threshold exceeded"
    service: str = "sample-service"
    resource: str = "/api/critical-operation"
    window: str = "last 5 minutes"
    threshold_ms: float = Field(default=8000, gt=0)
    p95_ms: float | None = None
    observed_count: int = Field(default=1, ge=0)
    max_duration_ms: float | None = None
    avg_duration_ms: float | None = None
    error_rate_percent: float | None = None
    trace_summaries: list[str] = Field(default_factory=list)
    error_samples: list[str] = Field(default_factory=list)
    monitor_url: str | None = None
    alert_id: str | None = None

@app.get("/health")
def health():
    return {"status": "ok", "version": "2.0.0", "analysis_engine": "LangChain"}

def analyze_with_context(payload: dict):
    normalized = normalize_alert(payload)

    cached = get_cached_analysis(normalized)
    if cached is not None:
        cached["cache_hit"] = True
        cached["ai_api_called"] = False
        return cached

    try:
        result, token_usage = analyze_alert(normalized)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Analysis failed: {type(exc).__name__}") from exc

    record_usage(token_usage.get("input_tokens", 0), token_usage.get("output_tokens", 0))
    output = {
        "alert": {
            "title": normalized["title"],
            "service": normalized["service"],
            "resource": normalized["resource"],
            "threshold_ms": normalized["threshold_ms"],
            "p95_ms": normalized.get("p95_ms"),
            "observed_count": normalized["observed_count"],
            "window": normalized["window"],
        },
        "analysis": result,
        "ai_api_called": True,
        "cache_hit": False,
        "token_usage": token_usage,
    }
    save_cached_analysis(normalized, output)

    # Optional: send the AI summary to a second Slack message via incoming webhook.
    output["slack_summary_sent"] = send_slack_summary(output)
    return output

@app.post("/analyze")
def analyze(request: AnalyzeRequest):
    return analyze_with_context(request.model_dump())

@app.post("/webhooks/datadog")
def datadog_webhook(payload: dict, x_webhook_token: str | None = None):
    """Receive a Datadog monitor webhook and enrich it with optional read-only context."""
    expected_token = os.getenv("DATADOG_WEBHOOK_TOKEN", "").strip()
    if expected_token and x_webhook_token != expected_token:
        raise HTTPException(status_code=401, detail="Invalid webhook token.")

    title = str(payload.get("title") or payload.get("event_title") or "Datadog p95 latency alert")
    message = str(payload.get("text") or payload.get("message") or "")
    tags = payload.get("tags") or []
    tag_text = " ".join(tags) if isinstance(tags, list) else str(tags)

    # Datadog monitor templates differ. Explicit structured fields take precedence;
    # the fallback parses the common human-readable 'Current value: 8.365 sec' format.
    p95_ms = payload.get("p95_ms") or payload.get("value_ms")
    if p95_ms is None:
        import re
        match = re.search(r"(?:mevcut değer|current value)\s*:\s*([0-9]+(?:[.,][0-9]+)?)\s*(?:sn|sec|seconds?)", message, re.I)
        if match:
            p95_ms = float(match.group(1).replace(",", ".")) * 1000

    threshold_ms = payload.get("threshold_ms")
    if threshold_ms is None:
        threshold_ms = float(os.getenv("LATENCY_THRESHOLD_MS", "8000"))

    service = str(payload.get("service") or "sample-service")
    resource = str(payload.get("resource") or payload.get("resource_name") or "/api/sample-operation")
    request = AnalyzeRequest(
        title=title,
        service=service,
        resource=resource,
        window=str(payload.get("window") or "last 5 minutes"),
        threshold_ms=float(threshold_ms),
        p95_ms=float(p95_ms) if p95_ms is not None else None,
        observed_count=int(payload.get("observed_count") or payload.get("count") or 1),
        max_duration_ms=payload.get("max_duration_ms"),
        avg_duration_ms=payload.get("avg_duration_ms"),
        error_rate_percent=payload.get("error_rate_percent"),
        trace_summaries=[message[:2000]] if message else [],
        error_samples=[tag_text[:1000]] if tag_text else [],
        monitor_url=payload.get("url") or payload.get("monitor_url"),
        alert_id=str(payload.get("id") or payload.get("alert_id") or ""),
    )
    normalized = request.model_dump()
    normalized["datadog_context"] = fetch_context(service, resource)
    return analyze_with_context(normalized)

@app.get("/metrics/usage")
def metrics():
    return usage_summary()
