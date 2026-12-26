"""Recruiter / admin score override with promotion and demotion rules and a full audit trail.

Rules
- The original automated score is never overwritten; the override is stored beside it and `final_score` prefers it.
- The round score is recomputed from final scores. If the try's pass/fail result changes:
    * promotion (FAILED -> PASSED) is allowed. If that makes all five rounds passed in an active attempt the attempt
      is completed and the final evaluation is built.
    * demotion (PASSED -> FAILED) is refused (409) when a later round has already been attempted, because the
      candidate has progressed on the strength of that pass. Lower the score of an answer in a round that is the
      latest one attempted, or discuss with an administrator.
    * demoting round 5 of a COMPLETED attempt reopens the attempt, unless the candidate already has another open
      attempt for the role (409).
"""
from django.db import transaction
from django.utils import timezone

from apps.common.audit import log_action
from apps.evaluations import services as ev
from apps.interviews import services as engine
from apps.interviews.models import AttemptRound, InterviewAttempt
from apps.interviews.services import InterviewError

from .models import FinalEvaluation

MIN_REASON = 10


def _notify(user, title, body, target):
    try:
        from apps.notifications.services import notify
    except ImportError:
        return
    notify(user, "evaluation.override", title, body, target)


@transaction.atomic
def apply_override(answer, actor, score, reason, request=None, clear=False):
    reason = (reason or "").strip()
    if not clear:
        if score is None or not 0 <= float(score) <= 100:
            raise InterviewError("Score must be between 0 and 100.", 400, "invalid_score")
        if len(reason) < MIN_REASON:
            raise InterviewError(f"Give a reason of at least {MIN_REASON} characters.", 400, "reason_required")
    q = answer.attempt_question
    ar = AttemptRound.objects.select_for_update().select_related("attempt").get(pk=q.attempt_round_id)
    attempt = InterviewAttempt.objects.select_for_update().get(pk=ar.attempt_id)
    if ar.state == AttemptRound.State.IN_PROGRESS:
        raise InterviewError("The round is still in progress.", 409, "round_open")

    old = {"override": float(answer.override_score) if answer.override_score is not None else None,
           "round_score": float(ar.score or 0), "round_state": ar.state}
    answer.override_score = None if clear else score
    answer.override_reason = "" if clear else reason[:500]
    answer.overridden_by = None if clear else actor
    answer.overridden_at = None if clear else timezone.now()
    answer.save(update_fields=["override_score", "override_reason", "overridden_by", "overridden_at", "updated_at"])
    new_score = ev.round_score(ar)
    new_passed = new_score >= ar.passing_score
    was_passed = ar.state == AttemptRound.State.PASSED

    if was_passed and not new_passed:
        later = attempt.rounds.filter(round_number__gt=ar.round_number).exists()
        if later:
            transaction.set_rollback(True)
            raise InterviewError("This would fail a round the candidate has already moved past. Lower the score only "
                                 "while it is the latest round attempted.", 409, "demotion_blocked")
        if attempt.status == InterviewAttempt.Status.COMPLETED and InterviewAttempt.objects.filter(
                candidate=attempt.candidate, role=attempt.role, status=InterviewAttempt.Status.IN_PROGRESS).exists():
            transaction.set_rollback(True)
            raise InterviewError("The candidate already has another open interview for this role.", 409,
                                 "demotion_blocked")
    ar.score = new_score
    if not was_passed and new_passed:
        ar.state = AttemptRound.State.PASSED
    elif was_passed and not new_passed:
        ar.state = AttemptRound.State.FAILED
    ar.save(update_fields=["score", "state", "updated_at"])
    engine_eval = ar.evaluation
    engine_eval.score, engine_eval.passed = new_score, ar.state == AttemptRound.State.PASSED
    engine_eval.save(update_fields=["score", "passed", "updated_at"])

    if ar.state != old["round_state"]:
        if ar.state == AttemptRound.State.PASSED:
            if attempt.status == InterviewAttempt.Status.IN_PROGRESS and all(
                    s["state"] == engine.SLOT_PASSED for s in engine.round_states(attempt)):
                engine._complete_attempt(attempt)
        else:
            if attempt.status == InterviewAttempt.Status.COMPLETED:
                attempt.status, attempt.completed_at = InterviewAttempt.Status.IN_PROGRESS, None
                attempt.save(update_fields=["status", "completed_at", "updated_at"])
                FinalEvaluation.objects.filter(attempt=attempt).delete()
    elif attempt.status == InterviewAttempt.Status.COMPLETED:
        passed_rounds = [s["passed_try"] for s in engine.round_states(attempt)]
        ev.build_final_evaluation(attempt, passed_rounds)

    log_action(actor, "evaluation.override_cleared" if clear else "evaluation.override", answer, request,
               attempt=str(attempt.public_id), round=ar.round_number, old=old,
               new={"override": None if clear else float(score), "round_score": new_score, "round_state": ar.state},
               reason=reason)
    verb = "removed a score adjustment on" if clear else "adjusted the score of an answer in"
    _notify(attempt.candidate, "Your interview score was reviewed",
            f"A reviewer {verb} {ar.title}. Your round score is now {new_score}%.", attempt)
    return {"round_number": ar.round_number, "round_score": new_score, "round_state": ar.state,
            "attempt_status": InterviewAttempt.objects.get(pk=attempt.pk).status}
