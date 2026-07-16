# AI / LLM Compliance (BYOK)

## Status

SupplyNexus AI features call **real generative LLM APIs**.

- ❌ No hardcoded model answers
- ❌ No mocked AI success responses
- ❌ No rule-based logic presented as the model
- ✅ Bring Your Own Key (BYOK)
- ✅ Provider + model configurable from UI
- ✅ Evaluators can test without editing source/.env

## Supported providers & default models

| Provider | Default model | Other selectable models |
|---|---|---|
| **OpenAI** | `gpt-4o-mini` | `gpt-4o`, `gpt-4.1-mini`, `gpt-4.1` |
| **Google Gemini** | `gemini-1.5-flash` | `gemini-1.5-pro`, `gemini-2.0-flash` |

## How evaluators configure AI (no code changes)

1. Login as `admin@supplynexus.com` / `Demo@12345`
2. Open sidebar **AI Settings**
3. Choose provider + model
4. Paste API key
5. Save
6. Click **Test Connection**
7. Use **AI Copilot** or AI endpoints

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/ai/settings` | View config (key masked) |
| PUT | `/api/v1/ai/settings` | Update provider/model/key |
| POST | `/api/v1/ai/settings/test` | Live connectivity test |
| GET | `/api/v1/ai/demand-forecast` | LLM demand forecast |
| GET | `/api/v1/ai/low-stock` | LLM stockout risk |
| GET | `/api/v1/ai/vendor-scores` | LLM vendor scoring |
| GET | `/api/v1/ai/warehouse-recommend/{order_id}` | LLM warehouse recommendation |
| GET | `/api/v1/ai/shipment-optimize/{order_id}` | LLM shipment optimization |
| GET | `/api/v1/ai/fraud-signals` | LLM risk/fraud analysis |
| GET | `/api/v1/ai/rebalance` | LLM inventory rebalance |
| GET | `/api/v1/ai/insights` | LLM executive brief |
| POST | `/api/v1/ai/copilot` | NL analytics chatbot |

## Architecture

```
UI AI Settings  →  PUT /ai/settings  →  runtime store (memory + ai_runtime_settings.json)
AI feature call →  build factual DB context  →  OpenAI/Gemini HTTP API  →  structured insight JSON
```

Factual SQL aggregations are **context only**. Final insight/actions come from the LLM.

## Security notes

- API keys are not returned in full by GET settings (masked)
- `ai_runtime_settings.json` is gitignored
- Only roles with `ai:configure` (admin/super_admin) can change keys
- AI query permission (`ai:query`) is separate from configure
- Prefer evaluator-provided keys during live phase; do not commit secrets
