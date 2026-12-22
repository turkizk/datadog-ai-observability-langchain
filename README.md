# Datadog AI Observability

LangChain-powered analysis for Datadog APM **p95 latency** alerts. This public portfolio demo uses synthetic, generic examples only. It intentionally excludes real channel names, internal endpoint paths, monitor URLs, service identifiers, credentials, and production telemetry.

## Workflow

**Datadog monitor → existing Slack alert (unchanged) + parallel Datadog webhook → FastAPI → optional read-only Datadog context lookup → LangChain incident analysis → optional AI follow-up in Slack**

The service does not need to read the existing Slack channel. Keep the monitor's current Slack notification enabled and add a second, parallel Webhook notification to the same Datadog monitor. The webhook invokes this analyzer. If desired, the analyzer can post a separate AI summary to Slack using its own incoming webhook.

> A Slack incoming webhook can send messages to Slack; it cannot listen to messages already posted in a channel. Listening to Slack would require a Slack app with Events API subscriptions and appropriate permissions. The parallel Datadog webhook is the simpler design and preserves the current alert flow.

## Alert pattern represented by the demo

- Signal: APM response latency percentile (**p95**)
- Threshold: **8,000 ms (8 seconds)**
- Evaluation window: **last 5 minutes**
- Example observed p95: **8,365 ms (8.365 seconds)**

These are based on the alert format shown by the project owner. The sample service/resource names and payload are synthetic and anonymized. The app does not create or modify Datadog monitors; the existing monitor remains responsible for evaluation and triggering.

## Features

1. Receives a Datadog monitor webhook at `POST /webhooks/datadog`.
2. Maps structured fields from common webhook payloads and can parse a human-readable current-value message such as `Current value: 8.365 sec`.
3. Optionally queries Datadog Metrics API and Logs API for additional read-only context.
4. Sends alert facts and retrieved context to LangChain for structured analysis: severity, summary, hypotheses, evidence, checks, and next actions.
5. Optionally posts a separate AI analysis message to Slack.
6. Deduplicates repeated payloads using a local SQLite cache and exposes token usage.

The Datadog API enrichment currently supports configured metric queries and recent error-log searches. It does **not** perform a full trace/span search. If credentials or queries are missing, the analysis must say that live context was not retrieved; it must not invent evidence.

## Setup (Windows / Anaconda)

```bash
conda create -n datadog-ai python=3.11 -y
conda activate datadog-ai
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, then add credentials locally. Never commit `.env`.

## Configuration

- `OPENAI_API_KEY`: required for live LangChain analysis.
- `OPENAI_MODEL`: model name, default `gpt-4.1-mini`.
- `SLACK_WEBHOOK_URL`: optional Slack incoming webhook for the AI follow-up.
- `LATENCY_THRESHOLD_MS`: default `8000`.
- `DD_SITE`, `DD_API_KEY`, `DD_APP_KEY`: optional Datadog read-only API credentials.
- `DD_METRIC_QUERY`: optional Datadog metric query valid in your account.
- `DD_LOGS_QUERY`: optional Datadog Logs search query. If blank, a service-scoped error-log query is attempted for a non-demo service name.
- `DATADOG_WEBHOOK_TOKEN`: optional shared secret. If configured, the sender must provide `X-Webhook-Token`.

Use least-privilege Datadog credentials. API calls are read-only. Never paste credentials into source code, screenshots, GitHub issues, or chat.

## Connect the monitor

1. Leave the current Datadog-to-Slack notification as it is.
2. Add a **Webhook** notification to the same Datadog monitor.
3. Set its destination to `https://YOUR-HOST/webhooks/datadog`.
4. Protect the endpoint with `DATADOG_WEBHOOK_TOKEN` or an authenticated gateway. Use HTTPS.
5. Set `SLACK_WEBHOOK_URL` only if you want the AI report delivered as an additional Slack message.

Datadog webhook templates can differ. Prefer sending structured fields such as `service`, `resource`, `threshold_ms`, `p95_ms`, `window`, `id`, and `text`. If only message text is supplied, the parser attempts to extract a `Current value: 8.365 sec`-style value. Review and adapt the field mapping to the actual monitor template before enabling it.

## Run and test

```bash
uvicorn app:app --reload
pytest -q
```

Open `http://127.0.0.1:8000/docs` for the API interface. Send `sample_alert.json` to `/analyze` for a synthetic test. `/webhooks/datadog` additionally attempts Datadog context enrichment when configured.

## Endpoints

- `GET /health`
- `POST /analyze`
- `POST /webhooks/datadog`
- `GET /metrics/usage`

## Security and limitations

- Public repo content is synthetic and generic. Do not add real channel names, internal routes, monitor URLs, logs, traces, customer information, or secrets.
- Keep `.env` out of Git. Rotate any credential that has ever been committed or shared.
- Use HTTPS and authenticate webhook traffic.
- The AI assessment is advisory. It distinguishes evidence from hypotheses and does not execute remediation.
- SQLite is suitable for a local demo/single process; production needs shared storage, queueing, rate limits, access controls, monitoring, and load testing.
- Unit tests do not verify live Datadog, OpenAI, or Slack connectivity. Validate integrations in a sandbox before production use.
