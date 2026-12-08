# CallMate AI 2.0 – Team B Backend API & Security Documentation

## 1. Intelligent AI & Multilingual NLU Endpoints

- **`GET /api/v1/assistant/health?probe=false`** (`assistant.py`)
  - Requires authenticated user (`get_current_user`).
  - Returns sanitized AI provider diagnostics (`openai_configured`, `openai_model`, `openai_base_url`, `openai_org_configured`, `openai_project_configured`, `gemini_configured`, `last_diagnostic`). Raw keys are never exposed.
  - Passing `probe=true` runs a live `GET /v1/models` probe using `OPENAI_ORG_ID` and `OPENAI_PROJECT_ID` headers if set, classifying `insufficient_quota` (HTTP 429), `invalid_credentials` (HTTP 401/403), `rate_limited`, or `network_error`.

- **`POST /api/v1/assistant/chat`** (`assistant.py`, rate-limited: 30 req/min)
  - Detects English (`en`), Hindi (`hi`), and Kannada (`kn`) via `IntentService.classify`.
  - Reads active approved `UserMemory` items only when `AI_MEMORY` `ConsentRecord` is not `REVOKED`. Never reads private call transcripts into AI memory.
  - When a side-effect intent (`OUTBOUND_CALL`, `SCHEDULE_CALL`, `SEND_SMS`, `SEND_EMAIL`, `SAVE_MEMORY`, `CREATE_AUTOMATION`) is detected, stages a `PendingAction` in `PENDING_CONFIRMATION` state without executing automatically.

## 2. Voice Intelligence (STT / TTS / Voice Commands)

- **`POST /api/v1/audio/transcribe`** (`audio.py`, rate-limited: 20 req/min)
  - Multipart upload (`file`, optional `language`: `en|hi|kn`).
  - Calls OpenAI Whisper (`/audio/transcriptions`). Never returns fabricated transcripts; returns HTTP `503` (`stt_unconfigured`) when `OPENAI_API_KEY` is missing or HTTP `429`/`502` on provider errors.

- **`POST /api/v1/audio/synthesize`** (`audio.py`, rate-limited: 20 req/min)
  - JSON body: `{ text, language, voice, speed, title }`.
  - Maps profile voice aliases onto OpenAI TTS voices and stores real MP3 output as a user-owned `AudioAsset`. Returns HTTP `503` (`tts_unconfigured`) if `OPENAI_API_KEY` is unset.

- **`POST /api/v1/audio/voice-command`** (`audio.py`, rate-limited: 20 req/min)
  - Transcribes uploaded speech -> executes `AssistantService.generate_reply` -> stages `PendingAction` if side-effect intent is detected -> optionally synthesizes voice response (`synthesize_reply=true`).

## 3. Personal AI Memory & Consent Governance

- **`GET /api/v1/memories`**, **`POST /api/v1/memories`**, **`DELETE /api/v1/memories/{memory_id}`** (`memories.py`)
  - Requires `explicit_confirmation=true` for storage. Enforces strict tenant isolation (`user_id == current_user.id`).
  - Checks latest `AI_MEMORY` `ConsentRecord`: if `REVOKED`, `GET /memories` returns `consent_status: "REVOKED"` with `memories: []` and `POST /memories` returns `403 Forbidden`.
- **`POST /api/v1/memories/consent/grant`** / **`POST /api/v1/memories/consent/revoke`** (`memories.py`)
- **`GET /api/v1/consent`**, **`POST /api/v1/consent`**, **`POST /api/v1/consent/{consent_id}/revoke`** (`consent.py`)
  - Manages user-owned `ConsentRecord` entries across `AI_MEMORY`, `OUTBOUND_CALL`, `SMS_DISPATCH`, `EMAIL_DISPATCH`, and `AUTOMATION` with audit logs.

## 4. Calling, Twilio Webhooks & Messaging Delivery

- **`POST /api/v1/calls/outbound`** (`calls.py`, rate-limited: 15 req/min)
  - Requires `confirmed=true`, verifies `OUTBOUND_CALL` `ConsentRecord` is not `REVOKED`, initiates via `TelephonyService.initiate_call`, and logs `CallLog` + `AuditLog`. When `TELEPHONY_PROVIDER=twilio` is selected without valid credentials, returns an explicit failure (`502`) rather than faking mock success.
- **`GET|POST /api/v1/webhooks/twilio/twiml`**, **`POST /api/v1/webhooks/twilio/inbound`**, **`POST /api/v1/webhooks/telephony/callback`** (`webhooks.py`)
  - Validates `X-Twilio-Signature` (via `twilio.request_validator.RequestValidator`) and `X-CallMate-Signature` (HMAC-SHA256).
  - Routes inbound callers to owning users via `Contact.phone`, generates English/Hindi/Kannada TwiML, records `ProviderWebhookEvent` and `CallLog`, and populates `CallLog.summary` & `action_items` via `AIService.extract_summary_and_action_items`.
- **`POST /api/v1/communications/send`** & **`POST /api/v1/communications/deliveries/{delivery_id}/retry`** (`communications.py`)
  - Enforces `confirmed=true`, `SMS_DISPATCH`/`EMAIL_DISPATCH` `ConsentRecord`, and `idempotency_key` deduplication.
  - Safe retry blocks already-`SENT` deliveries (`409 Conflict`) and enforces `max_retries`.

## 5. Pending Action Confirmation & Recurring Automations

- **`GET /api/v1/actions/pending`**, **`POST /api/v1/actions/{action_id}/confirm`**, **`POST /api/v1/actions/{action_id}/reject`** (`actions.py`)
  - Only authorized confirmation endpoint to execute staged `PENDING_CONFIRMATION` side-effect actions.
  - Enforces caller ownership (`404` otherwise), single execution (`409` on replay), expiration (`410`), and active `ConsentRecord` (`403` on revoked consent).
- **`GET /api/v1/automations`**, **`POST /api/v1/automations`**, **`POST /api/v1/automations/{rule_id}/toggle`**, **`DELETE /api/v1/automations/{rule_id}`** (`automations.py`)
  - Supports `daily`, `weekly`, and `monthly` schedules using Python `zoneinfo` + `tzdata` native IANA DST timezones and calling windows (`calling_window_start`..`calling_window_end`).
  - `automation_worker.py` & `scheduler.py` enforce `last_run_key` duplicate prevention, calling-window deferral, retry backoff on transient call dispatch errors, recovery of stale `INITIATING` jobs, and full `arq` `WorkerSettings` (`cron(arq_run_scheduler_tick, second={0, 15, 30, 45})` with `RedisSettings.from_dsn(settings.REDIS_URL)`).

## 6. Database Schema & Migrations

- Additive SQLAlchemy models: `PendingAction` (`pending_actions`), `AutomationRule` (`automation_rules`), plus `idempotency_key`, `retry_count`, and `max_retries` columns on `communication_deliveries`.
- Initialized Alembic configuration (`backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_callmate_2_0_schema.py`) verified against both live SQLite (`upgrade head`) and PostgreSQL offline DDL generation alongside `backend/app/core/check_database.py`.
