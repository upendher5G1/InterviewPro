"""Client for the bundled /sandbox service. Not exercised against a running container in this repo's CI."""
import httpx

from .base import CodeExecutionError, Executor


class SandboxExecutor(Executor):
    name = "sandbox"
    languages = ("python",)

    def __init__(self, *, url, token, timeout=20, transport=None):
        if not token:
            raise CodeExecutionError("SANDBOX_TOKEN is not set.")
        self.url, self.token, self.timeout, self.transport = url.rstrip("/"), token, timeout, transport

    def run(self, *, language, code, stdin="", time_limit=5):
        self.check_language(language)
        try:
            with httpx.Client(timeout=self.timeout + time_limit, transport=self.transport) as client:
                r = client.post(f"{self.url}/run", headers={"Authorization": f"Bearer {self.token}"},
                                json={"language": language, "code": code, "stdin": stdin, "time_limit": time_limit})
        except httpx.HTTPError as exc:
            raise CodeExecutionError(f"Could not reach the code sandbox: {type(exc).__name__}") from exc
        if r.status_code == 429:
            raise CodeExecutionError("The code sandbox is busy. Try again in a moment.")
        if r.status_code >= 400:
            raise CodeExecutionError(f"The code sandbox returned HTTP {r.status_code}.")
        try:
            data = r.json()
            return {"status": data["status"], "stdout": data.get("stdout", ""), "stderr": data.get("stderr", ""),
                    "time_ms": int(data.get("time_ms", 0))}
        except (KeyError, ValueError, TypeError) as exc:
            raise CodeExecutionError("Unexpected response from the code sandbox.") from exc
