# Architecture

```
React (Vite)  --HTTPS-->  Django REST (daphne ASGI)  --> PostgreSQL
     |  \--WebSocket-->   Channels consumers  <--> Redis (channel layer, cache, Celery broker)
     |                    Celery worker + beat (retention purge)
     |                    services/*: ai, speech, avatar, code_execution, payments (interfaces + adapters)
     \--WebRTC media--> other participant (direct or via TURN). The server relays only signaling.
Sandbox (FastAPI, internal network)  <-- code execution requests from Django
```

* **Service layer:** views are thin, business rules live in `apps/*/services.py`, so rules are enforced on the backend regardless of the UI.
* **Round state is derived:** each round is LOCKED / AVAILABLE / IN_PROGRESS / PASSED / FAILED from stored attempts. One open attempt per candidate and role (partial unique constraint).
* **Question selection:** difficulty mix by experience level, a history window of the last 5 tries, bank first, then AI or offline generation, then least-recently-used fallback. Questions are snapshotted into each attempt so later bank edits do not change past results.
* **Provider independence:** AI, speech, avatar, code execution and payments each have a small interface and swappable adapters chosen by environment variables.
* **Admin:** a declarative resource registry drives generic CRUD plus a schema endpoint, so the admin UI renders forms without per-model code. All writes are audited.
