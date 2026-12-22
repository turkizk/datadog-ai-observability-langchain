import os
import requests

def send_slack_summary(payload: dict) -> bool:
    webhook = os.getenv("SLACK_WEBHOOK_URL", "").strip()
    if not webhook:
        return False

    analysis = payload.get("analysis", {})
    alert = payload.get("alert", {})
    text = (
        f"*AI incident analysis: {analysis.get('severity', 'UNKNOWN')}*\n"
        f"*Alert:* {alert.get('title')}\n"
        f"*Service/resource:* {alert.get('service')} — {alert.get('resource')}\n"
        f"*Summary:* {analysis.get('summary')}\n"
        f"*Likely causes:* {', '.join(analysis.get('likely_causes', [])) or 'Not determined'}\n"
        f"*Next checks:* {', '.join(analysis.get('recommended_checks', [])) or 'Review traces'}"
    )
    try:
        response = requests.post(webhook, json={"text": text}, timeout=5)
        response.raise_for_status()
        return True
    except requests.RequestException:
        # Do not fail the analysis response because an optional notification failed.
        return False
