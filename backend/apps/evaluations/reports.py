"""Builds the explainable report for an interview attempt. One builder feeds the API, the PDF and recruiters."""
from apps.interviews import services as engine
from apps.interviews.models import AttemptRound, InterviewAttempt

BASIS = ("Scores are based only on the content of answers: correctness, relevance, completeness, clarity and practical "
         "understanding. Voice, facial expression, accent, eye contact and personality are never scored.")


def _answer_view(q, for_recruiter):
    answer = getattr(q, "answer", None)
    ev = (answer.evaluation if answer else {}) or {}
    item = {
        "id": str(q.public_id), "order": q.order, "text": q.text, "question_type": q.question_type,
        "difficulty": q.difficulty, "is_follow_up": q.is_follow_up, "answered": answer is not None,
        "options": q.options if q.question_type == "MCQ" else [],
    }
    if answer is None:
        return item
    item.update({
        "answer_id": str(answer.public_id), "answer_text": answer.answer_text, "selected_option": answer.selected_option,
        "code": answer.code, "input_mode": answer.input_mode, "skipped": answer.skipped, "timed_out": answer.timed_out,
        "time_taken_seconds": answer.time_taken_seconds,
        "ai_score": float(answer.score) if answer.score is not None else None,
        "final_score": float(answer.final_score) if answer.final_score is not None else None,
        "overridden": answer.override_score is not None,
        "correct_option": q.correct_option if q.question_type == "MCQ" else None,
        "feedback": {
            "correctness": ev.get("correctness"), "explanation": ev.get("explanation", ""),
            "strengths": ev.get("strengths", []), "weaknesses": ev.get("weaknesses", []),
            "relevant_points": ev.get("relevant_points", []), "missing_concepts": ev.get("missing_concepts", []),
            "improved_answer": ev.get("improved_answer") or q.reference_answer,
            "learning_recommendations": ev.get("learning_recommendations", []),
            "dimension_scores": ev.get("dimension_scores", {}), "evaluator": answer.evaluator,
            "fallback": ev.get("fallback", False), "tests": ev.get("tests"),
        },
    })
    if answer.override_score is not None:
        item["override"] = {"score": float(answer.override_score), "reason": answer.override_reason,
                            "by": answer.overridden_by.email if answer.overridden_by and for_recruiter else "a reviewer",
                            "at": answer.overridden_at}
    return item


def _round_view(slot, tries, for_recruiter):
    rep = slot["passed_try"] or (tries[-1] if tries else None)
    data = {"round_number": slot["round_number"], "title": slot["title"], "round_type": slot["round_type"],
            "state": slot["state"], "passing_score": slot["passing_score"], "best_score": slot["best_score"],
            "tries": [{"try_number": t.try_number, "state": t.state, "score": float(t.score) if t.score is not None else None,
                       "ended_early": t.ended_early, "completed_at": t.completed_at} for t in tries],
            "evaluation": None, "questions": []}
    if rep is not None:
        ev = getattr(rep, "evaluation", None)
        if ev:
            data["evaluation"] = {"score": float(ev.score), "passed": ev.passed, "summary": ev.summary,
                                  "strengths": ev.strengths, "weaknesses": ev.weaknesses,
                                  "recommended_topics": ev.recommended_topics, "dimension_scores": ev.dimension_scores,
                                  "evaluator": ev.evaluator}
        qs = rep.questions.select_related("answer", "answer__overridden_by").order_by("order")
        data["questions"] = [_answer_view(q, for_recruiter) for q in qs]
        data["reported_try"] = rep.try_number
    return data


def previous_attempt_comparison(attempt):
    prev = (InterviewAttempt.objects.filter(candidate=attempt.candidate, role=attempt.role,
                                            started_at__lt=attempt.started_at).exclude(pk=attempt.pk)
            .order_by("-started_at").first())
    if prev is None:
        return None
    now, before = engine.round_states(attempt), engine.round_states(prev)
    rounds = []
    for a, b in zip(now, before):
        diff = (round(a["best_score"] - b["best_score"], 1)
                if a["best_score"] is not None and b["best_score"] is not None else None)
        rounds.append({"round_number": a["round_number"], "title": a["title"], "current": a["best_score"],
                       "previous": b["best_score"], "change": diff})
    return {"previous_attempt_id": str(prev.public_id), "previous_started_at": prev.started_at, "rounds": rounds}


def build_report(attempt, *, for_recruiter=False):
    rounds_qs = attempt.rounds.select_related("evaluation").order_by("round_number", "try_number")
    by_round = {}
    for r in rounds_qs:
        by_round.setdefault(r.round_number, []).append(r)
    rounds = [_round_view(slot, by_round.get(slot["round_number"], []), for_recruiter)
              for slot in engine.round_states(attempt)]
    final = getattr(attempt, "final_evaluation", None)
    all_topics = []
    for r in rounds:
        if r["evaluation"]:
            all_topics += r["evaluation"]["recommended_topics"]
    return {
        "attempt_id": str(attempt.public_id), "candidate": attempt.candidate.email,
        "role": attempt.role.name, "status": attempt.status, "experience_level": attempt.experience_level,
        "started_at": attempt.started_at, "completed_at": attempt.completed_at,
        "final": ({"overall_score": float(final.overall_score), "passed": final.passed,
                   "round_scores": final.round_scores, "summary": final.summary, "strengths": final.strengths,
                   "weaknesses": final.weaknesses, "areas_to_improve": final.areas_to_improve,
                   "recommended_topics": final.recommended_topics, "evaluator": final.evaluator} if final else None),
        "rounds": rounds, "study_plan": list(dict.fromkeys(all_topics))[:12],
        "comparison": previous_attempt_comparison(attempt), "evaluation_basis": BASIS,
    }
