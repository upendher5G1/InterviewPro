"""Scoring orchestration: per-answer evaluation, per-round and final summaries.

Scores are always computed on the server from dimension scores and the round's weights. If the configured AI
provider fails, the offline heuristic is used and the result says so (`fallback`), it is never silently presented
as AI output.
"""
import logging
from decimal import Decimal

from services.ai import AIProviderError, get_ai_service
from services.ai.offline import OfflineService
from services.ai.schema import correctness_from_score, weighted_score

from .models import EvaluationMetric, FinalEvaluation, RoundEvaluation

log = logging.getLogger(__name__)


def question_payload(q):
    return {"text": q.text, "difficulty": q.difficulty, "question_type": q.question_type, "keywords": q.keywords,
            "reference_answer": q.reference_answer}


def evaluate_text(question, answer_text, weights, experience_level, allow_follow_up):
    """Returns (score, evaluation dict). Falls back to the offline evaluator when the provider is unavailable."""
    payload = question_payload(question)
    fallback = False
    try:
        result = get_ai_service().evaluate_answer(question=payload, answer_text=answer_text, weights=weights,
                                                  experience_level=experience_level, allow_follow_up=allow_follow_up)
    except AIProviderError as exc:
        log.warning("AI evaluation failed, using offline heuristic: %s", exc)
        result = OfflineService().evaluate_answer(question=payload, answer_text=answer_text, weights=weights,
                                                  experience_level=experience_level, allow_follow_up=allow_follow_up)
        fallback = True
    score = weighted_score(result["dimension_scores"], weights)
    result["correctness"] = result.get("correctness") or correctness_from_score(score)
    result["fallback"] = fallback
    return score, result


def evaluate_mcq(question, selected):
    correct = bool(selected) and selected == question.correct_option
    score = 100.0 if correct else 0.0
    return score, {
        "dimension_scores": {"technical_correctness": score}, "correctness": "CORRECT" if correct else "INCORRECT",
        "explanation": question.reference_answer, "evaluator": "auto-graded (multiple choice)",
        "strengths": [], "weaknesses": [] if correct else ["Selected the wrong option."],
        "missing_concepts": [], "relevant_points": [], "learning_recommendations": [], "follow_up": None,
        "fallback": False,
    }


def zero_evaluation(reason):
    return {"dimension_scores": {"technical_correctness": 0.0}, "correctness": "INCORRECT", "explanation": reason,
            "evaluator": "system", "strengths": [], "weaknesses": [reason], "missing_concepts": [],
            "relevant_points": [], "learning_recommendations": [], "follow_up": None, "fallback": False}


def record_metrics(answer, evaluation, weights):
    answer.metrics.all().delete()
    for dim, value in evaluation["dimension_scores"].items():
        EvaluationMetric.objects.create(answer=answer, dimension=dim, score=Decimal(str(value)),
                                        weight=Decimal(str(weights.get(dim, 0) or 0)))


def question_scores(attempt_round):
    """Score per main question: the mean of the answer and any of its follow-ups. Unanswered counts as 0."""
    main = [q for q in attempt_round.questions.all() if not q.is_follow_up]
    out = []
    for q in main:
        group = [q] + list(q.follow_ups.all())
        values = []
        for item in group:
            answer = getattr(item, "answer", None)
            final = answer.final_score if answer else None
            values.append(float(final) if final is not None else 0.0)
        out.append((q, sum(values) / len(values)))
    return out


def round_score(attempt_round):
    scores = question_scores(attempt_round)
    return round(sum(s for _, s in scores) / len(scores), 1) if scores else 0.0


def build_round_evaluation(attempt_round, passed):
    scores = question_scores(attempt_round)
    score = round(sum(s for _, s in scores) / len(scores), 1) if scores else 0.0
    digest, dim_totals = [], {}
    for q, s in scores:
        answer = getattr(q, "answer", None)
        ev = (answer.evaluation if answer else {}) or {}
        digest.append({"question": q.text, "score": s, "missing": ev.get("missing_concepts", [])})
        for dim, value in (ev.get("dimension_scores") or {}).items():
            dim_totals.setdefault(dim, []).append(float(value))
    dims = {d: round(sum(v) / len(v), 1) for d, v in dim_totals.items()}
    try:
        summary = get_ai_service().summarize_round(round_title=attempt_round.title, score=score, passed=passed,
                                                   answers=digest)
    except AIProviderError as exc:
        log.warning("AI round summary failed, using offline summary: %s", exc)
        summary = OfflineService().summarize_round(round_title=attempt_round.title, score=score, passed=passed,
                                                   answers=digest)
    evaluation, _ = RoundEvaluation.objects.update_or_create(
        attempt_round=attempt_round,
        defaults={"score": score, "passed": passed, "summary": summary["summary"], "strengths": summary["strengths"],
                  "weaknesses": summary["weaknesses"], "recommended_topics": summary["recommended_topics"],
                  "dimension_scores": dims, "evaluator": summary["evaluator"]})
    return evaluation


def build_final_evaluation(attempt, passed_rounds):
    """passed_rounds: the PASSED AttemptRound of each round number (best/passing try)."""
    round_scores = {str(r.round_number): float(r.score or 0) for r in passed_rounds}
    overall = round(sum(round_scores.values()) / len(round_scores), 1) if round_scores else 0.0
    strengths, weaknesses, topics = [], [], []
    for r in passed_rounds:
        ev = getattr(r, "evaluation", None)
        if ev:
            strengths += ev.strengths[:2]
            weaknesses += ev.weaknesses[:2]
            topics += ev.recommended_topics
    evaluator = next((r.evaluation.evaluator for r in passed_rounds if getattr(r, "evaluation", None)), "")
    final, _ = FinalEvaluation.objects.update_or_create(
        attempt=attempt,
        defaults={"overall_score": overall, "passed": True, "round_scores": round_scores,
                  "summary": (f"Completed all five rounds for {attempt.role.name} with an overall score of "
                              f"{overall}%."),
                  "strengths": strengths[:8], "weaknesses": weaknesses[:8],
                  "areas_to_improve": list(dict.fromkeys(topics))[:8],
                  "recommended_topics": list(dict.fromkeys(topics))[:8], "evaluator": evaluator})
    return final
