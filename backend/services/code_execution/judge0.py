"""Judge0 adapter (self-hosted or RapidAPI). Written against Judge0's documented REST API; not exercised against a
live server in this repo."""
import httpx

from .base import CodeExecutionError, Executor

LANGUAGE_IDS = {"python": 71, "javascript": 63, "java": 62, "cpp": 54}


class Judge0Executor(Executor):
    name = "judge0"
    languages = tuple(LANGUAGE_IDS)

    def __init__(self, *, url, api_key="", timeout=30, transport=None):
        if not url:
            raise CodeExecutionError("JUDGE0_URL is not set.")
        self.url, self.api_key, self.timeout, self.transport = url.rstrip("/"), api_key, timeout, transport

    def run(self, *, language, code, stdin="", time_limit=5):
        self.check_language(language)
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["X-Auth-Token"] = self.api_key
        body = {"source_code": code, "language_id": LANGUAGE_IDS[language], "stdin": stdin,
                "cpu_time_limit": time_limit, "wall_time_limit": time_limit + 5, "memory_limit": 262144}
        try:
            with httpx.Client(timeout=self.timeout + time_limit, transport=self.transport) as client:
                r = client.post(f"{self.url}/submissions?base64_encoded=false&wait=true", headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise CodeExecutionError(f"Could not reach Judge0: {type(exc).__name__}") from exc
        if r.status_code >= 400:
            raise CodeExecutionError(f"Judge0 returned HTTP {r.status_code}.")
        try:
            data = r.json()
            status_id = data["status"]["id"]
        except (KeyError, ValueError, TypeError) as exc:
            raise CodeExecutionError("Unexpected response from Judge0.") from exc
        status = ("ok" if status_id == 3 else "timeout" if status_id == 5 else "compile_error" if status_id == 6
                  else "runtime_error")
        if status_id == 13:
            raise CodeExecutionError("Judge0 reported an internal error.")
        return {"status": status, "stdout": data.get("stdout") or "",
                "stderr": (data.get("stderr") or data.get("compile_output") or "")[:4000],
                "time_ms": int(float(data.get("time") or 0) * 1000)}
