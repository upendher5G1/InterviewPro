"""HTTP front for runner.py. Only the interview backend should be able to reach this service."""
import hmac
import os
import threading

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from runner import run_python

TOKEN = os.environ.get("SANDBOX_TOKEN", "")
MAX_CONCURRENT = int(os.environ.get("SANDBOX_MAX_CONCURRENT", "4"))
slots = threading.BoundedSemaphore(MAX_CONCURRENT)
app = FastAPI(title="InterviewPro code sandbox", docs_url=None, redoc_url=None)


class RunRequest(BaseModel):
    language: str = Field(pattern="^python$")
    code: str = Field(max_length=20000)
    stdin: str = Field(default="", max_length=65536)
    time_limit: int = Field(default=5, ge=1, le=10)


def require_token(authorization: str = Header(default="")):
    if not TOKEN:
        raise HTTPException(503, "SANDBOX_TOKEN is not configured")
    supplied = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied.encode(), TOKEN.encode()):
        raise HTTPException(401, "invalid token")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/run", dependencies=[Depends(require_token)])
def run(req: RunRequest):
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "sandbox busy")
    try:
        return run_python(req.code, req.stdin, req.time_limit)
    finally:
        slots.release()
