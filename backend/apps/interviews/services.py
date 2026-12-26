"""Interview engine. All progression rules live here so the API cannot be used to skip around them.

Slot state of a round (derived, never trusted from the client):
  PASSED       any try of this round passed (a passed round stays passed)
  IN_PROGRESS  a try is currently open
  AVAILABLE    previous round passed (or this is round 1) and no try yet
  FAILED       tries exist, none passed, none open -> retry allowed
  LOCKED       the previous round is not passed
"""
import logging
import random
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from apps.ai_interviewer import services as ai_chat
from apps.ai_interviewer.models import AIMessage
from apps.common.audit import log_action
from apps.evaluations import services as ev
from apps.question_bank.models import QuestionBank, RoundType, question_hash
from apps.resumes.services import usable_primary_resume
from services.ai import AIProviderError, get_ai_service
from services.ai.offline import OfflineService

from .models import (ROUND_RANGES, ROUND_TITLES, ROUND_TYPES, AttemptQuestion, AttemptRound, CandidateAnswer,
                     InterviewAttempt, InterviewRound, InterviewTemplate, QuestionAttemptHistory)

log = logging.getLogger(__name__)

SLOT_LOCKED, SLOT_AVAILABLE, SLOT_IN_PROGRESS, SLOT_PASSED, SLOT_FAILED = (
    "LOCKED", "AVAILABLE", "IN_PROGRESS", "PASSED", "FAILED")

DEFAULT_COUNTS = {1: 6, 2: 10, 3: 5, 4: 10, 5: 10}
DEFAULT_SECONDS = {1: 240, 2: 240, 3: 300, 4: 180, 5: 240}
DEFAULT_WEIGHTS = {
    1: {"relevance": 25, "communication_clarity": 25, "practical_understanding": 20, "technical_correctness": 20,
        "answer_completeness": 10},
    2: {"technical_correctness": 40, "problem_solving": 15, "practical_understanding": 15, "answer_completeness": 15,
        "communication_clarity": 10, "relevance": 5},
    3: {"technical_correctness": 40, "problem_solving": 30, "practical_understanding": 20, "answer_completeness": 10},
    4: {"communication_clarity": 30, "relevance": 20, "practical_understanding": 20, "answer_completeness": 15,
        "problem_solving": 15},
    5: {"problem_solving": 25, "practical_understanding": 25, "communication_clarity": 20, "relevance": 15,
        "answer_completeness": 15},
}
DIFFICULTY_MIX = {"FRESHER": (50, 40, 10), "JUNIOR": (30, 50, 20), "MID": (20, 50, 30), "SENIOR": (10, 40, 50)}


class InterviewError(Exception):
    def __init__(self, message, status=400, code="invalid"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


# ---------------------------------------------------------------- templates
def ensure_default_template():
    template = InterviewTemplate.objects.filter(is_default=True, role=None).first()
    if template:
        return template
    template = InterviewTemplate.objects.create(
        name="Standard five-round interview", is_default=True,
        history_window=settings.INTERVIEW_HISTORY_WINDOW_DEFAULT,
        default_passing_score=settings.INTERVIEW_DEFAULT_PASSING_SCORE)
    for n in range(1, 6):
        InterviewRound.objects.create(
            template=template, round_number=n, round_type=ROUND_TYPES[n], title=ROUND_TITLES[n],
            question_count=DEFAULT_COUNTS[n], passing_score=template.default_passing_score,
            time_limit_seconds=DEFAULT_SECONDS[n], weights=DEFAULT_WEIGHTS[n], follow_ups_max=2 if n != 3 else 0)
    return template


def resolve_template(role):
    template = (InterviewTemplate.objects.filter(role=role, is_active=True).first()
                or InterviewTemplate.objects.filter(is_default=True, is_active=True).first()
                or ensure_default_template())
    if template.rounds.count() != 5:  # an incomplete custom template must never leave a hole in the sequence
        template = ensure_default_template()
    return template


def _snapshot_config(template):
    return {"template": template.name, "history_window": template.history_window,
            "rounds": [{"round_number": r.round_number, "round_type": r.round_type, "title": r.title,
                        "question_count": r.question_count, "passing_score": r.passing_score,
                        "time_limit_seconds": r.time_limit_seconds, "weights": r.weights,
                        "follow_ups_max": r.follow_ups_max} for r in template.rounds.order_by("round_number")]}


def _round_config(attempt, number):
    for r in attempt.config["rounds"]:
        if r["round_number"] == number:
            return r
    raise InterviewError("Unknown round.", 404, "round_not_found")


# ------------------------------------------------------------------ attempts
def _entitlement_check(user):
    try:
        from apps.subscriptions.services import can_start_interview
    except ImportError:
        return
    allowed, reason = can_start_interview(user)
    if not allowed:
        raise InterviewError(reason or "Your plan does not allow starting another interview.", 402, "plan_limit")


def start_attempt(user, role, request=None):
    """Returns (attempt, created). Starting twice for the same role returns the open attempt."""
    if not role.is_active:
        raise InterviewError("This role is not available.", 400, "role_inactive")
    existing = InterviewAttempt.objects.filter(candidate=user, role=role, status=InterviewAttempt.Status.IN_PROGRESS).first()
    if existing:
        return existing, False
    resume = usable_primary_resume(user)
    if resume is None:
        raise InterviewError("Upload a resume before starting an interview.", 400, "resume_required")
    _entitlement_check(user)
    template = resolve_template(role)
    profile = getattr(user, "candidate_profile", None)
    try:
        with transaction.atomic():
            attempt = InterviewAttempt.objects.create(
                candidate=user, role=role, template=template, resume=resume, resume_text=resume.extracted_text[:30000],
                experience_level=profile.experience_level if profile else "FRESHER", config=_snapshot_config(template))
    except IntegrityError:  # a concurrent request opened it first
        attempt = InterviewAttempt.objects.get(candidate=user, role=role, status=InterviewAttempt.Status.IN_PROGRESS)
        return attempt, False
    log_action(user, "interview.start", attempt, request, role=role.name)
    return attempt, True


def round_states(attempt):
    tries = {}
    for r in attempt.rounds.all().order_by("round_number", "try_number"):
        tries.setdefault(r.round_number, []).append(r)
    states, previous_passed = [], True
    for cfg in attempt.config["rounds"]:
        n = cfg["round_number"]
        slot = tries.get(n, [])
        passed = next((t for t in slot if t.state == AttemptRound.State.PASSED), None)
        open_try = next((t for t in slot if t.state == AttemptRound.State.IN_PROGRESS), None)
        if passed:
            state = SLOT_PASSED
        elif open_try:
            state = SLOT_IN_PROGRESS
        elif previous_passed:
            state = SLOT_FAILED if slot else SLOT_AVAILABLE
        else:
            state = SLOT_LOCKED
        finished = [t for t in slot if t.score is not None and t.state != AttemptRound.State.IN_PROGRESS]
        states.append({"round_number": n, "round_type": cfg["round_type"], "title": cfg["title"], "state": state,
                       "question_count": cfg["question_count"], "passing_score": cfg["passing_score"],
                       "tries": len(slot), "best_score": max((float(t.score) for t in finished), default=None),
                       "passed_try": passed, "open_try": open_try})
        previous_passed = state == SLOT_PASSED
    return states


def _slot(attempt, number):
    for s in round_states(attempt):
        if s["round_number"] == number:
            return s
    raise InterviewError("Unknown round.", 404, "round_not_found")


def _require_active(attempt):
    if attempt.status != InterviewAttempt.Status.IN_PROGRESS:
        raise InterviewError("This interview is no longer active.", 409, "attempt_closed")


# ------------------------------------------------------- question selection
def _split(total, mix):
    raw = [total * m / 100 for m in mix]
    counts = [int(x) for x in raw]
    for i in sorted(range(3), key=lambda i: raw[i] - counts[i], reverse=True)[: total - sum(counts)]:
        counts[i] += 1
    return dict(zip(("EASY", "MEDIUM", "HARD"), counts))


def _recent_try_ids(attempt, number, window):
    qs = (AttemptRound.objects.filter(attempt__candidate=attempt.candidate, attempt__role=attempt.role,
                                      round_number=number).order_by("-started_at").values_list("id", flat=True))
    return list(qs[:window])


def _history_hashes(attempt, number, window):
    ids = _recent_try_ids(attempt, number, window)
    return set(QuestionAttemptHistory.objects.filter(attempt_round_id__in=ids).values_list("text_hash", flat=True))


def _bank_pool(attempt, round_type):
    role = attempt.role
    audience = [QuestionBank.Audience.ALL, QuestionBank.Audience.IT if role.is_technical else QuestionBank.Audience.NON_IT]
    qs = QuestionBank.objects.filter(is_active=True, round_type=round_type).filter(
        Q(role=role) | Q(role__isnull=True, audience__in=audience))
    if round_type == RoundType.CODING and settings.CODE_EXECUTOR == "disabled":
        qs = qs.exclude(question_type=QuestionBank.QuestionType.CODING)  # never ask what we cannot grade
    return qs


def _spec(attempt, cfg, count, mix, exclude):
    skills = list(attempt.role.skills.values_list("name", flat=True))
    return {"role": attempt.role.name, "category": attempt.role.category.code, "round_type": cfg["round_type"],
            "experience_level": attempt.experience_level, "count": count, "skills": skills,
            "difficulty_mix": mix, "exclude": exclude, "resume_text": attempt.resume_text if cfg["round_type"] == "RESUME" else "",
            "question_types": ["MCQ", "TASK"] if cfg["round_type"] == "CODING" else ["WRITTEN"]}


def _generate(spec):
    try:
        return get_ai_service().generate_questions(spec), False
    except AIProviderError as exc:
        log.warning("Question generation failed, using offline templates: %s", exc)
        return OfflineService().generate_questions(spec), True


def _persist_generated(role, round_type, items, source):
    saved = []
    for q in items:
        h = question_hash(q["text"])
        existing = QuestionBank.objects.filter(text_hash=h, round_type=round_type, role=role).first()
        if existing:
            saved.append(existing)
            continue
        saved.append(QuestionBank.objects.create(
            role=role, audience=QuestionBank.Audience.ALL, round_type=round_type, question_type=q["question_type"],
            difficulty=q["difficulty"], text=q["text"], options=q.get("options", []),
            correct_option=q.get("correct_option", ""), reference_answer=q.get("reference_answer", ""),
            keywords=q.get("keywords", []), skills=q.get("skills", []),
            time_limit_seconds=q.get("time_limit_seconds", 180), source=source))
    return saved


def _from_bank(bank_q):
    return {"bank": bank_q, "text": bank_q.text, "question_type": bank_q.question_type, "difficulty": bank_q.difficulty,
            "options": bank_q.options, "correct_option": bank_q.correct_option,
            "reference_answer": bank_q.reference_answer, "keywords": bank_q.keywords, "test_cases": bank_q.test_cases,
            "starter_code": bank_q.starter_code, "language": bank_q.language, "skills": bank_q.skills,
            "time_limit_seconds": bank_q.time_limit_seconds, "source": bank_q.source}


def select_questions(attempt, cfg, try_number):
    number, count, round_type = cfg["round_number"], cfg["question_count"], cfg["round_type"]
    window = attempt.config.get("history_window", 5)
    seen = _history_hashes(attempt, number, window)
    mix = _split(count, DIFFICULTY_MIX.get(attempt.experience_level, DIFFICULTY_MIX["FRESHER"]))

    if round_type == RoundType.RESUME:  # generated from this candidate's resume, never stored in the shared bank
        prior = list(AttemptQuestion.objects.filter(attempt_round_id__in=_recent_try_ids(attempt, number, window))
                     .values_list("text", flat=True))
        source = "OFFLINE" if settings.AI_PROVIDER == "mock" else "AI"
        out = []

        def collect(items):
            for q in items:
                if question_hash(q["text"]) in seen or any(o["text"] == q["text"] for o in out):
                    continue
                out.append({**q, "bank": None, "source": source, "options": [], "correct_option": "",
                            "test_cases": [], "starter_code": "", "language": ""})

        items, _ = _generate(_spec(attempt, cfg, count + 6, mix, prior))
        collect(items)
        if len(out) < count:  # the pool of fresh wording is exhausted: allow the least-recent repeats rather than block
            items, _ = _generate(_spec(attempt, cfg, count + 6, mix, []))
            seen = set()
            collect(items)
        if len(out) < count:
            raise InterviewError("Could not prepare enough questions from the resume. Try again or add more detail to "
                                 "your resume.", 503, "generation_failed")
        return sorted(out[:count], key=lambda q: ("EASY", "MEDIUM", "HARD").index(q["difficulty"]))

    pool = list(_bank_pool(attempt, round_type))
    fresh = [q for q in pool if q.text_hash not in seen]
    chosen = []

    def take(bucket, n):
        random.shuffle(bucket)
        picked = bucket[:n]
        chosen.extend(picked)
        for p in picked:
            fresh.remove(p)

    if round_type == RoundType.CODING and attempt.role.is_technical and settings.CODE_EXECUTOR != "disabled":
        quota = min(2, max(1, count // 3))  # a practical round for IT roles must include real code
        take([q for q in fresh if q.question_type == QuestionBank.QuestionType.CODING], quota)
    if round_type == RoundType.CODING:  # a few objective, auto-graded questions in every practical round
        take([q for q in fresh if q.question_type == QuestionBank.QuestionType.MCQ], min(2, max(1, count // 3)))
    for difficulty, n in mix.items():
        take([q for q in fresh if q.difficulty == difficulty], max(0, n - sum(1 for c in chosen if c.difficulty == difficulty)))
    if len(chosen) < count:  # fill from any difficulty
        take(list(fresh), count - len(chosen))
    if len(chosen) < count:  # generate new ones, add them to the bank, then use them
        need = count - len(chosen)
        spec = _spec(attempt, cfg, need + 2, {"EASY": 1, "MEDIUM": need, "HARD": 1},
                     [q.text for q in pool][:25])
        items, offline = _generate(spec)
        role = attempt.role if round_type in (RoundType.TECHNICAL, RoundType.CODING) else None
        saved = _persist_generated(role, round_type, items, "OFFLINE" if offline else "AI")
        extra = [q for q in saved if q.text_hash not in seen and q not in chosen]
        chosen.extend(extra[:need])
    if len(chosen) < count:  # everything has been used recently: reuse the least recently asked
        last_used = {h: t for h, t in QuestionAttemptHistory.objects.filter(
            candidate=attempt.candidate, role=attempt.role, round_number=number).values_list("text_hash", "used_at")}
        leftovers = sorted([q for q in pool if q not in chosen], key=lambda q: last_used.get(q.text_hash, datetime.min.replace(tzinfo=dt_timezone.utc)))
        chosen.extend(leftovers[: count - len(chosen)])
    if len(chosen) < count:
        raise InterviewError("Not enough questions are available for this round yet.", 503, "not_enough_questions")
    chosen = sorted(chosen[:count], key=lambda q: ("EASY", "MEDIUM", "HARD").index(q.difficulty))
    return [_from_bank(q) for q in chosen]


def _shuffle_options(q):
    """Re-letter options in random order so the correct answer is not always in the same position."""
    if q["question_type"] != "MCQ" or not q["options"]:
        return q
    options = [dict(o) for o in q["options"]]
    correct_text = next((o["text"] for o in options if o["id"] == q["correct_option"]), None)
    random.shuffle(options)
    for i, o in enumerate(options):
        o["id"] = "abcdef"[i]
    q = dict(q)
    q["options"] = options
    q["correct_option"] = next((o["id"] for o in options if o["text"] == correct_text), q["correct_option"])
    return q


# ------------------------------------------------------------------- rounds
@transaction.atomic
def start_round(attempt, number, *, retry=False, request=None):
    attempt = InterviewAttempt.objects.select_for_update().get(pk=attempt.pk)
    _require_active(attempt)
    slot = _slot(attempt, number)
    if slot["state"] == SLOT_PASSED:
        raise InterviewError("You already passed this round.", 409, "round_passed")
    if slot["state"] == SLOT_LOCKED:
        raise InterviewError("Pass the previous round first.", 403, "round_locked")
    if slot["state"] == SLOT_IN_PROGRESS:
        return slot["open_try"], False
    if retry and slot["state"] != SLOT_FAILED:
        raise InterviewError("Only a failed round can be retried.", 409, "not_failed")
    if not retry and slot["state"] == SLOT_FAILED:
        raise InterviewError("This round was not passed. Use retry to take it again.", 409, "retry_required")
    cfg = _round_config(attempt, number)
    questions = select_questions(attempt, cfg, slot["tries"] + 1)
    try:
        ar = AttemptRound.objects.create(
            attempt=attempt, round_number=number, try_number=slot["tries"] + 1, round_type=cfg["round_type"],
            title=cfg["title"], passing_score=cfg["passing_score"], weights=cfg["weights"],
            follow_ups_max=cfg["follow_ups_max"], question_count=len(questions))
    except IntegrityError:
        raise InterviewError("This round is already open.", 409, "round_open")
    for order, raw in enumerate(questions, start=1):
        q = _shuffle_options(raw)
        limit = min(q["time_limit_seconds"] or cfg["time_limit_seconds"], cfg["time_limit_seconds"] * 3)
        aq = AttemptQuestion.objects.create(
            attempt_round=ar, order=order, bank_question=q["bank"], text_hash=question_hash(q["text"]),
            source=q.get("source", "MANUAL"), question_type=q["question_type"], difficulty=q["difficulty"],
            text=q["text"], options=q["options"], correct_option=q["correct_option"],
            reference_answer=q["reference_answer"], keywords=q["keywords"], test_cases=q["test_cases"],
            starter_code=q["starter_code"], language=q["language"], skills=q["skills"], time_limit_seconds=limit)
        QuestionAttemptHistory.objects.create(candidate=attempt.candidate, role=attempt.role, round_number=number,
                                              attempt_round=ar, question=q["bank"], text_hash=aq.text_hash)
    ai_chat.open_conversation(ar, attempt.candidate.get_full_name() if hasattr(attempt.candidate, "get_full_name") else "")
    first = current_question(ar)
    if first:
        ai_chat.log(ar, AIMessage.Sender.AI, AIMessage.Kind.QUESTION, first.text, first)
    log_action(attempt.candidate, "interview.round_retry" if retry else "interview.round_start", ar,
               request, round=number, try_number=ar.try_number)
    return ar, True


def current_question(ar):
    """The first unanswered question. Presenting it starts its timer."""
    q = ar.questions.filter(answer__isnull=True).order_by("order").first()
    if q and q.presented_at is None:
        q.presented_at = timezone.now()
        q.save(update_fields=["presented_at"])
    return q


def deadline(q):
    if not q.presented_at:
        return None
    return q.presented_at + timedelta(seconds=q.time_limit_seconds + settings.INTERVIEW_ANSWER_GRACE_SECONDS)


def seconds_remaining(q):
    d = deadline(q)
    return None if d is None else max(0, int((d - timezone.now()).total_seconds()) - settings.INTERVIEW_ANSWER_GRACE_SECONDS)


def _save_answer(q, *, score, evaluation, evaluator, weights, **fields):
    answer = CandidateAnswer.objects.create(
        attempt_question=q, score=score, evaluation=evaluation, evaluator=evaluator,
        status=CandidateAnswer.Status.EVALUATED, **fields)
    ev.record_metrics(answer, evaluation, weights)
    return answer


def sweep_timeouts(ar):
    """Record a zero-scored timed-out answer for an overdue current question, then continue. Safe to call often."""
    for _ in range(ar.question_count + 5):
        if ar.state != AttemptRound.State.IN_PROGRESS:
            return
        q = current_question(ar)
        if q is None:
            _finish_if_done(ar)
            return
        if timezone.now() <= deadline(q):
            return
        _save_answer(q, score=0.0, evaluation=ev.zero_evaluation("No answer was submitted before the time limit."),
                     evaluator="system", weights=ar.weights, timed_out=True, time_taken_seconds=q.time_limit_seconds)
        ai_chat.log(ar, AIMessage.Sender.SYSTEM, AIMessage.Kind.NOTICE, "Time ran out for that question.", q)
        nxt = current_question(ar)
        if nxt:
            ai_chat.log(ar, AIMessage.Sender.AI, AIMessage.Kind.QUESTION, nxt.text, nxt)
        else:
            _finish_if_done(ar)
            return


def _finish_if_done(ar):
    ar.refresh_from_db()
    if ar.state == AttemptRound.State.IN_PROGRESS and not ar.questions.filter(answer__isnull=True).exists():
        finalize_round(ar)


def _insert_follow_up(ar, parent, text):
    later = list(ar.questions.filter(order__gt=parent.order).order_by("-order"))
    for item in later:  # make room right after the parent (descending so the unique order never collides)
        item.order += 1
        item.save(update_fields=["order"])
    return AttemptQuestion.objects.create(
        attempt_round=ar, order=parent.order + 1, bank_question=None, text_hash=question_hash(text), source="AI",
        question_type="WRITTEN", difficulty=parent.difficulty, text=text, reference_answer="", keywords=[],
        skills=parent.skills, time_limit_seconds=min(parent.time_limit_seconds, 180), is_follow_up=True, parent=parent)


MAX_ANSWER_CHARS = 10000


@transaction.atomic
def submit_answer(ar, question_public_id, data, request=None):
    ar = AttemptRound.objects.select_for_update().select_related("attempt", "attempt__candidate").get(pk=ar.pk)
    if ar.state != AttemptRound.State.IN_PROGRESS or ar.attempt.status != InterviewAttempt.Status.IN_PROGRESS:
        raise InterviewError("This round is not open.", 409, "round_closed")
    sweep_timeouts(ar)
    ar.refresh_from_db()
    if ar.state != AttemptRound.State.IN_PROGRESS:
        raise InterviewError("Time ran out and the round has been finalised.", 409, "round_closed")
    q = current_question(ar)
    if q is None or str(q.public_id) != str(question_public_id):
        raise InterviewError("Answer the current question first.", 409, "not_current_question")

    skipped = bool(data.get("skipped"))
    text = (data.get("answer_text") or "").strip()
    option = (data.get("selected_option") or "").strip().lower()
    code = data.get("code") or ""
    if max(len(text), len(code)) > MAX_ANSWER_CHARS:
        raise InterviewError("Answer is too long.", 400, "too_long")
    taken = int((timezone.now() - q.presented_at).total_seconds())
    common = {"input_mode": data.get("input_mode") or "TEXT", "time_taken_seconds": min(taken, q.time_limit_seconds)}
    follow_text = None

    if skipped:
        _save_answer(q, score=0.0, evaluation=ev.zero_evaluation("The question was skipped."), evaluator="system",
                     weights=ar.weights, skipped=True, **common)
    elif q.question_type == "MCQ":
        if option not in {o["id"] for o in q.options}:
            raise InterviewError("Choose one of the listed options.", 400, "invalid_option")
        score, evaluation = ev.evaluate_mcq(q, option)
        _save_answer(q, score=score, evaluation=evaluation, evaluator=evaluation["evaluator"], weights=ar.weights,
                     selected_option=option, **common)
    elif q.question_type == "CODING":
        if not code.strip():
            raise InterviewError("Submit some code or skip the question.", 400, "empty_answer")
        from services.code_execution import CodeExecutionError, grade_submission
        try:
            score, evaluation = grade_submission(q, code, data.get("language") or q.language)
        except CodeExecutionError as exc:  # nothing is saved: the candidate can retry or skip
            raise InterviewError(f"Your code could not be graded right now: {exc}", 503, "code_execution_unavailable")
        _save_answer(q, score=score, evaluation=evaluation, evaluator=evaluation.get("evaluator", "code-executor"),
                     weights=ar.weights, code=code, language=data.get("language") or q.language, **common)
    else:
        if not text:
            raise InterviewError("Write an answer or skip the question.", 400, "empty_answer")
        used = ar.questions.filter(is_follow_up=True).count()
        allow = (not q.is_follow_up and used < ar.follow_ups_max and ai_chat.follow_ups_enabled(ar))
        score, evaluation = ev.evaluate_text(q, text, ar.weights, ar.attempt.experience_level, allow)
        answer = _save_answer(q, score=score, evaluation=evaluation, evaluator=evaluation.get("evaluator", ""),
                              weights=ar.weights, answer_text=text, **common)
        if data.get("transcript_source") in ("BROWSER_STT", "PROVIDER_STT") and common["input_mode"] == "VOICE":
            from apps.ai_interviewer.models import Transcript
            Transcript.objects.create(answer=answer, text=text, source=data["transcript_source"])
        if allow and evaluation.get("follow_up"):
            follow_text = evaluation["follow_up"]

    ai_chat.log(ar, AIMessage.Sender.CANDIDATE, AIMessage.Kind.ANSWER,
                "(skipped)" if skipped else (text or option or code), q)
    if follow_text:
        follow = _insert_follow_up(ar, q, follow_text)
        ai_chat.log(ar, AIMessage.Sender.AI, AIMessage.Kind.FOLLOW_UP, follow_text, follow)
    nxt = current_question(ar)
    if nxt is None:
        finalize_round(ar)
    elif not follow_text:
        ai_chat.log(ar, AIMessage.Sender.AI, AIMessage.Kind.QUESTION, nxt.text, nxt)
    ar.refresh_from_db()
    return ar


def finalize_round(ar, *, ended_early=False, request=None):
    """Closes a try. Unanswered questions count as zero. Pass/fail uses the snapshotted passing score."""
    with transaction.atomic():
        ar = AttemptRound.objects.select_for_update().select_related("attempt", "attempt__candidate").get(pk=ar.pk)
        if ar.state != AttemptRound.State.IN_PROGRESS:
            return ar
        score = ev.round_score(ar)
        passed = score >= ar.passing_score and not ended_early
        ar.score, ar.ended_early = score, ended_early
        ar.state = AttemptRound.State.PASSED if passed else AttemptRound.State.FAILED
        ar.completed_at = timezone.now()
        ar.save(update_fields=["score", "ended_early", "state", "completed_at", "updated_at"])
        ev.build_round_evaluation(ar, passed)
        ai_chat.close_conversation(ar)
        _notify_round(ar, passed)
        ai_chat.publish(ar.attempt.public_id, {"type": "round.finished", "round": ar.round_number, "state": ar.state,
                                               "score": float(score), "passed": passed})
        attempt = ar.attempt
        if passed and all(s["state"] == SLOT_PASSED for s in round_states(attempt)):
            _complete_attempt(attempt)
    return ar


def _complete_attempt(attempt):
    passed_rounds = [s["passed_try"] for s in round_states(attempt)]
    ev.build_final_evaluation(attempt, passed_rounds)
    attempt.status = InterviewAttempt.Status.COMPLETED
    attempt.completed_at = timezone.now()
    attempt.save(update_fields=["status", "completed_at", "updated_at"])
    log_action(attempt.candidate, "interview.completed", attempt)
    _notify(attempt.candidate, "interview.completed", "Interview completed",
            f"You passed all five rounds for {attempt.role.name}. Your report is ready.", attempt)


def end_attempt(attempt, request=None):
    with transaction.atomic():
        attempt = InterviewAttempt.objects.select_for_update().get(pk=attempt.pk)
        _require_active(attempt)
        for ar in attempt.rounds.filter(state=AttemptRound.State.IN_PROGRESS):
            finalize_round(ar, ended_early=True)
        attempt.refresh_from_db()
        if attempt.status == InterviewAttempt.Status.IN_PROGRESS:
            attempt.status = InterviewAttempt.Status.ABANDONED
            attempt.completed_at = timezone.now()
            attempt.save(update_fields=["status", "completed_at", "updated_at"])
    log_action(attempt.candidate, "interview.ended_early", attempt, request)
    return attempt


def _notify(user, kind, title, body, target):
    try:
        from apps.notifications.services import notify
    except ImportError:
        return
    notify(user, kind, title, body, target)


def _notify_round(ar, passed):
    verb = "passed" if passed else "did not pass"
    _notify(ar.attempt.candidate, "interview.round", f"Round {ar.round_number} result",
            f"You {verb} {ar.title} with {ar.score}% (passing score {ar.passing_score}%).", ar)
