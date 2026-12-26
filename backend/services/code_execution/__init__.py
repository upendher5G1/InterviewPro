"""Code execution behind one interface. Candidate code is NEVER executed in the Django process: it is sent to a
separate sandbox service (see /sandbox) or to a Judge0 server. With CODE_EXECUTOR=disabled the platform simply does
not offer coding questions."""
from django.conf import settings

from .base import CodeExecutionDisabled, CodeExecutionError, Executor
from .grading import grade_submission, run_tests


def get_executor(transport=None) -> Executor:
    mode = settings.CODE_EXECUTOR
    if mode == "disabled":
        raise CodeExecutionDisabled("Code execution is not enabled on this platform.")
    if mode == "sandbox":
        from .sandbox_client import SandboxExecutor
        return SandboxExecutor(url=settings.SANDBOX_URL, token=settings.SANDBOX_TOKEN, transport=transport)
    if mode == "judge0":
        from .judge0 import Judge0Executor
        return Judge0Executor(url=settings.JUDGE0_URL, api_key=settings.JUDGE0_API_KEY, transport=transport)
    raise CodeExecutionError(f"Unknown CODE_EXECUTOR '{mode}'.")


__all__ = ["get_executor", "grade_submission", "run_tests", "CodeExecutionDisabled", "CodeExecutionError", "Executor"]
