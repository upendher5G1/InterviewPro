# What is real, what is mocked, what is untested

Be skeptical of anything not in the "tested" column.

| Area | Built | Tested how |
|---|---|---|
| Accounts, JWT, roles, profiles, resumes, jobs, applications | yes | automated tests (SQLite) plus browser smoke test |
| Interview engine: 5 rounds, pass marks, retries, snapshots, timeouts, follow-ups | yes | automated tests plus browser smoke test |
| Question bank | 1,053 seeded questions across 18 roles | seeding idempotency tested. Content quality is for you to review |
| Reports, PDF, dashboards, recruiter override with audit trail | yes | automated tests plus browser (report page and PDF download) |
| Offline evaluator (`AI_PROVIDER=mock`) | yes | **Keyword heuristic, not AI.** The UI says so |
| OpenAI-compatible and Anthropic adapters | yes | **Only against a mocked HTTP transport. Never called a live API** |
| Code sandbox service | yes | 12 tests with real subprocesses on Linux. It is a speed bump, not a hardened jail: use Judge0 or stronger isolation for hostile public use |
| Judge0 adapter | yes | **mocked only** |
| Browser speech (STT/TTS) | yes | Chromium only for page load. Voice itself needs manual testing in Chrome/Edge |
| OpenAI-compatible STT/TTS adapters | yes | **mocked only** |
| Avatar | **interface only, not integrated** | the UI and API report this honestly. No avatar renders |
| WebSockets (notifications, interview events) | yes | channels in-memory layer in tests, plus a real daphne process in the browser (notifications, chat) |
| Live video (WebRTC) | yes | two real Chromium browsers with fake camera: connection, chat, consent sync. **Not tested across real networks or with a TURN server** |
| Recording | yes, client-side MediaRecorder, upload only with both consents, retention purge | automated tests for consent rules. Upload path not exercised in a browser |
| Billing: mock provider | yes | browser purchase flow |
| Billing: Razorpay | yes (HMAC verification, idempotent activation) | **mocked only. Never run against Razorpay** |
| Admin: stats, generic CRUD, broadcast, audit log | yes | automated tests plus browser |
| Data export and account deletion | yes | automated tests |
| Docker, compose, render.yaml, CI | written | compose files validated with `docker compose config`; **images were not built and Render/Vercel were not deployed from here** |

## Environment limits of the build
* All automated tests ran on SQLite, with Redis absent. The health-check test needs Redis and passes on your machine with `docker compose up -d`. **Your first PostgreSQL and Redis run is the real test.**
* The sandbox could not reach live AI, payment, speech or video services.

## Known limitations
* A server cannot stop a browser from recording locally. It only refuses uploads without consent from both parties.
* Evaluations use answer content only. No facial emotion, personality inference, eye contact or accent scoring exists anywhere, by design.
* Plan prices (INR 499 / 4990) are placeholders. Change them in the admin Plans screen.
* Free plan limit defaults to 3 interviews per month (admin Platform settings: `free_interviews_per_month`).
