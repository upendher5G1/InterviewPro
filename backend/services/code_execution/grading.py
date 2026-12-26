from .base import CodeExecutionError


def _norm(text):
    return "\n".join(line.rstrip() for line in (text or "").replace("\r\n", "\n").strip().split("\n"))


def run_tests(executor, test_cases, code, language, *, time_limit=5, include_hidden=True):
    """Runs the code against each test. Hidden test inputs/outputs are never included in the returned detail."""
    results = []
    for i, case in enumerate(test_cases, start=1):
        hidden = bool(case.get("hidden"))
        if hidden and not include_hidden:
            continue
        out = executor.run(language=language, code=code, stdin=case.get("input", ""), time_limit=time_limit)
        passed = out["status"] == "ok" and _norm(out["stdout"]) == _norm(case.get("expected", ""))
        item = {"index": i, "hidden": hidden, "passed": passed, "status": out["status"], "time_ms": out["time_ms"]}
        if not hidden:
            item.update({"input": case.get("input", ""), "expected": case.get("expected", ""),
                         "actual": out["stdout"][:2000], "error": out["stderr"][:1000]})
        elif out["status"] != "ok":
            item["error"] = out["status"]
        results.append(item)
    return results


def grade_submission(question, code, language):
    """Score = share of tests passed. Returns (score, evaluation dict) in the same shape as other evaluators."""
    from . import get_executor
    if not question.test_cases:
        raise CodeExecutionError("This question has no test cases to grade against.")
    executor = get_executor()
    results = run_tests(executor, question.test_cases, code, language)
    passed = sum(r["passed"] for r in results)
    score = round(100.0 * passed / len(results), 1)
    visible_fail = [r for r in results if not r["hidden"] and not r["passed"]]
    return score, {
        "dimension_scores": {"technical_correctness": score},
        "correctness": "CORRECT" if passed == len(results) else "PARTIAL" if passed else "INCORRECT",
        "explanation": f"Passed {passed} of {len(results)} automated tests.",
        "evaluator": f"automated tests ({executor.name})", "tests": results,
        "strengths": ["All automated tests passed."] if passed == len(results) else [],
        "weaknesses": ([f"{len(results) - passed} test(s) failed."] if passed != len(results) else []),
        "missing_concepts": [], "relevant_points": [], "learning_recommendations": [],
        "follow_up": None, "fallback": False,
        "improved_answer": "", "visible_failures": [r["index"] for r in visible_fail],
    }
