class CodeExecutionError(Exception):
    pass


class CodeExecutionDisabled(CodeExecutionError):
    pass


class Executor:
    """run() returns {"status": ok|runtime_error|timeout|compile_error, "stdout", "stderr", "time_ms"}."""

    name = "executor"
    languages: tuple = ()

    def run(self, *, language: str, code: str, stdin: str = "", time_limit: int = 5) -> dict:
        raise NotImplementedError

    def check_language(self, language):
        if language not in self.languages:
            raise CodeExecutionError(f"Language '{language}' is not supported. Supported: {', '.join(self.languages)}.")
