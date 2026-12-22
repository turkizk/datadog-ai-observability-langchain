import os
from pydantic import BaseModel, Field
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

class IncidentAnalysis(BaseModel):
    severity: str = Field(description="LOW, MEDIUM, or HIGH")
    summary: str
    likely_causes: list[str]
    evidence: list[str]
    recommended_checks: list[str]
    next_actions: list[str]
    confidence: float = Field(ge=0, le=1)
    insufficient_data: bool

SYSTEM_PROMPT = """
You are an experienced site reliability engineer assisting with Datadog APM incidents.
Analyze only the alert facts supplied. Do not invent metrics, traces, deployments, database
problems, or causal relationships. Separate observed evidence from hypotheses.
A latency threshold alert means slow traces were observed; it does not by itself prove
the root cause. If evidence is insufficient, say so and recommend what to inspect next.
Prioritize read-only diagnostic checks. Never recommend destructive commands, production
configuration changes, restarts, or database writes as automatic actions.
Return a concise, technically useful incident assessment.
"""

PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", """
Analyze this Datadog latency alert.

Alert title: {title}
Service: {service}
Resource: {resource}
Window: {window}
Threshold: {threshold_ms} ms
Number of threshold breaches: {observed_count}
p95 latency: {p95_ms} ms
Maximum observed duration: {max_duration_ms}
Average duration: {avg_duration_ms}
Error rate: {error_rate_percent}
Trace summaries: {trace_summaries}
Error samples / tags: {error_samples}
Monitor URL: {monitor_url}
Additional Datadog API context (may be empty): {datadog_context}

Use API context only as observed evidence. If no live metrics/logs were retrieved, say that clearly.
Give likely causes only as hypotheses unless directly supported by evidence.
""")
])

def analyze_alert(alert: dict) -> tuple[dict, dict]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is missing. Add it to your local .env file.")

    model_name = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    llm = ChatOpenAI(
        model=model_name,
        temperature=0,
        timeout=30,
        max_retries=1,
        api_key=api_key,
    )
    chain = PROMPT | llm.with_structured_output(IncidentAnalysis)
    result = chain.invoke(alert)
    usage = getattr(result, "usage_metadata", None) or {}
    # Structured output objects do not consistently expose usage across providers;
    # if unavailable, report null rather than fabricating token counts.
    return result.model_dump(), {
        "input_tokens": usage.get("input_tokens", 0) if isinstance(usage, dict) else 0,
        "output_tokens": usage.get("output_tokens", 0) if isinstance(usage, dict) else 0,
        "model": model_name,
    }
