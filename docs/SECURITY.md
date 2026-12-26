# Security notes

* **Secrets:** all keys come from environment variables. `.env` is git-ignored. Nothing secret is in frontend code (`VITE_*` values are public by nature).
* **Auth:** JWT (15 min access, 7 day rotating refresh with blacklist). Roles are read from the database on every request, not from the token. Other users' objects return 404.
* **WebSockets:** browsers cannot send headers, so clients exchange their login for a single-use ticket (60 s, bound to one purpose) via `POST /api/v1/ws/ticket/`. Origin is validated against `ALLOWED_HOSTS`.
* **Video rooms:** joining requires being a participant, inside the join window. TURN credentials are HMAC time-limited (coturn REST scheme), never static.
* **Recording:** needs current consent from both participants, can be withdrawn, files are private, access is limited to the two participants, retention is enforced by a scheduled purge.
* **Candidate code:** never runs in the Django process. It goes to the sandbox service (or Judge0). The sandbox has CPU/memory/time limits, an empty environment and no network on the compose internal network.
* **Uploads:** type and magic-byte checks, size limits, stored privately, served only through authenticated endpoints.
* **Prompt injection:** resume and answer text is treated as data inside delimiters and scores are recomputed server-side. This reduces, but cannot eliminate, manipulation of an LLM evaluator, which is why recruiters can override and every override is audited.
* **Fairness:** no biometric or demeanour scoring. Reports state the evaluation basis.
* **Privacy:** `GET /api/v1/auth/me/export/` exports your data. `POST /api/v1/auth/me/delete/` deletes the account (password and typed confirmation).
* **Production:** `config.settings.prod` enforces HTTPS redirect, HSTS, secure cookies, a strong `SECRET_KEY`, explicit `ALLOWED_HOSTS` and no mock payments.
