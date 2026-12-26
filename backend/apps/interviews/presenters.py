"""API shapes. Candidate-facing question data never includes answers, rubric keywords or hidden test cases."""
from django.conf import settings

from . import services as svc


def question(q):
    return {
        "id": str(q.public_id), "order": q.order, "text": q.text, "question_type": q.question_type,
        "difficulty": q.difficulty, "options": q.options if q.question_type == "MCQ" else [],
        "starter_code": q.starter_code, "language": q.language, "is_follow_up": q.is_follow_up,
        "time_limit_seconds": q.time_limit_seconds, "seconds_remaining": svc.seconds_remaining(q),
        "sample_tests": [{"input": t["input"], "expected": t["expected"]} for t in q.test_cases if not t.get("hidden")],
    }


def round_summary(ar):
    return {"id": str(ar.public_id), "round_number": ar.round_number, "try_number": ar.try_number,
            "title": ar.title, "round_type": ar.round_type, "state": ar.state, "passing_score": ar.passing_score,
            "score": float(ar.score) if ar.score is not None else None, "question_count": ar.question_count,
            "ended_early": ar.ended_early, "started_at": ar.started_at, "completed_at": ar.completed_at}


def round_detail(ar):
    svc.sweep_timeouts(ar)
    ar.refresh_from_db()
    data = round_summary(ar)
    answered = ar.questions.filter(answer__isnull=False).count()
    total = ar.questions.count()
    current = svc.current_question(ar) if ar.state == "IN_PROGRESS" else None
    data.update({
        "answered": answered, "total_questions": total,
        "current_question": question(current) if current else None,
        "messages": [{"sender": m.sender, "kind": m.kind, "content": m.content, "created_at": m.created_at}
                     for m in ar.conversation.messages.all()] if hasattr(ar, "conversation") else [],
        "evaluator_note": None,
    })
    if ar.state != "IN_PROGRESS" and hasattr(ar, "evaluation"):
        e = ar.evaluation
        data["result"] = {"score": float(e.score), "passed": e.passed, "summary": e.summary, "strengths": e.strengths,
                          "weaknesses": e.weaknesses, "recommended_topics": e.recommended_topics,
                          "evaluator": e.evaluator}
    return data


def attempt_detail(attempt):
    rounds = []
    for s in svc.round_states(attempt):
        rounds.append({"round_number": s["round_number"], "round_type": s["round_type"], "title": s["title"],
                       "state": s["state"], "question_count": s["question_count"],
                       "passing_score": s["passing_score"], "tries": s["tries"], "best_score": s["best_score"],
                       "open_round_id": str(s["open_try"].public_id) if s["open_try"] else None})
    return {"id": str(attempt.public_id), "role": {"id": str(attempt.role.public_id), "name": attempt.role.name},
            "status": attempt.status, "experience_level": attempt.experience_level, "started_at": attempt.started_at,
            "completed_at": attempt.completed_at, "rounds": rounds,
            "ai_notice": ("Answers are scored by an offline heuristic (not AI). Configure an AI provider for real "
                          "evaluation.") if settings.AI_PROVIDER == "mock" else None}
