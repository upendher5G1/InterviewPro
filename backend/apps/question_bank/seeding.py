from apps.job_roles.models import JobRole
from services.ai.offline import OfflineService

from . import seed_data as d
from .models import QuestionBank, RoundType, question_hash

STARTER = "import sys\n\n# Read input with input() or sys.stdin, then print the answer.\n"
Q = QuestionBank


def _create(role, audience, round_type, qtype, difficulty, text, source, **extra):
    h = question_hash(text)
    exists = QuestionBank.objects.filter(text_hash=h, round_type=round_type, role=role).exists()
    if exists:
        return False
    QuestionBank.objects.create(role=role, audience=audience, round_type=round_type, question_type=qtype,
                                difficulty=difficulty, text=text, source=source, **extra)
    return True


def seed_question_bank() -> dict:
    """Idempotent: existing questions are left untouched."""
    created = 0
    for text, diff, kw, ref in d.HR:
        created += _create(None, Q.Audience.ALL, RoundType.HR, Q.QuestionType.WRITTEN, diff, text, Q.Source.MANUAL,
                           keywords=kw, reference_answer=ref, time_limit_seconds=180)
    for text, diff, kw, ref in d.MANAGERIAL:
        created += _create(None, Q.Audience.ALL, RoundType.MANAGERIAL, Q.QuestionType.WRITTEN, diff, text,
                           Q.Source.MANUAL, keywords=kw, reference_answer=ref, time_limit_seconds=240)
    for text, opts, correct, diff, why in d.MCQ_IT:
        created += _create(None, Q.Audience.IT, RoundType.CODING, Q.QuestionType.MCQ, diff, text, Q.Source.MANUAL,
                           options=[{"id": "abcd"[i], "text": o} for i, o in enumerate(opts)], correct_option=correct,
                           reference_answer=why, time_limit_seconds=60)
    for text, opts, correct, diff, why in d.MCQ_NON_IT:
        created += _create(None, Q.Audience.NON_IT, RoundType.CODING, Q.QuestionType.MCQ, diff, text, Q.Source.MANUAL,
                           options=[{"id": "abcd"[i], "text": o} for i, o in enumerate(opts)], correct_option=correct,
                           reference_answer=why, time_limit_seconds=60)
    for text, diff, cases in d.CODING:
        created += _create(None, Q.Audience.IT, RoundType.CODING, Q.QuestionType.CODING, diff, text, Q.Source.MANUAL,
                           test_cases=[{"input": i, "expected": e, "hidden": h} for i, e, h in cases],
                           starter_code=STARTER, language="python", time_limit_seconds=600)

    offline = OfflineService()
    for role in JobRole.objects.select_related("category").prefetch_related("skills"):
        for text, diff, kw, ref in d.ROLE_TECH.get(role.name, []) + d.NON_IT_TECH.get(role.name, []):
            created += _create(role, Q.Audience.ALL, RoundType.TECHNICAL, Q.QuestionType.WRITTEN, diff, text,
                               Q.Source.MANUAL, keywords=kw, reference_answer=ref, skills=[role.name],
                               time_limit_seconds=240)
        for text, kw in d.SCENARIOS.get(role.name, []):
            created += _create(role, Q.Audience.NON_IT, RoundType.CODING, Q.QuestionType.TASK, "MEDIUM", text,
                               Q.Source.MANUAL, keywords=kw, skills=[role.name], time_limit_seconds=300,
                               reference_answer="A strong answer is step by step, covers the key concepts, states "
                                                "assumptions and checks the outcome.")
        skills = list(role.skills.values_list("name", flat=True))
        spec = {"role": role.name, "category": role.category.code, "skills": skills, "experience_level": "JUNIOR",
                "difficulty_mix": {"EASY": len(skills), "MEDIUM": len(skills), "HARD": len(skills)}}
        for round_type in (RoundType.TECHNICAL, RoundType.CODING):
            for q in offline.generate_questions({**spec, "round_type": round_type}):
                created += _create(role, Q.Audience.ALL, round_type, q["question_type"], q["difficulty"], q["text"],
                                   Q.Source.TEMPLATE, keywords=q["keywords"], reference_answer=q["reference_answer"],
                                   skills=q["skills"], time_limit_seconds=q["time_limit_seconds"])
    return {"questions_created": created}
