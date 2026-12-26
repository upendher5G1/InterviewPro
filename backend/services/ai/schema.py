"""Shared vocabulary and strict validation of everything that comes back from a model (or the offline service)."""
DIMENSIONS = ["technical_correctness", "problem_solving", "communication_clarity", "relevance",
              "practical_understanding", "answer_completeness"]
DIFFICULTIES = ["EASY", "MEDIUM", "HARD"]
QUESTION_TYPES = ["MCQ", "WRITTEN", "CODING", "TASK"]
CORRECTNESS = ["CORRECT", "PARTIAL", "INCORRECT"]


def _clip(text, limit):
    return " ".join(str(text or "").split())[:limit]


def _str_list(values, max_items=8, limit=200):
    if not isinstance(values, list):
        return []
    out = []
    for v in values:
        if isinstance(v, (str, int, float)) and str(v).strip():
            out.append(_clip(v, limit))
        if len(out) >= max_items:
            break
    return out


def clamp_score(value, default=0.0):
    try:
        return max(0.0, min(100.0, float(value)))
    except (TypeError, ValueError):
        return default


def normalize_question(raw, allowed_types=None):
    """Returns a clean question dict, or None if the item is unusable."""
    if not isinstance(raw, dict):
        return None
    text = _clip(raw.get("text") or raw.get("question"), 900)
    if len(text) < 15:
        return None
    qtype = str(raw.get("question_type") or raw.get("type") or "WRITTEN").upper()
    if qtype not in QUESTION_TYPES or (allowed_types and qtype not in allowed_types):
        return None
    difficulty = str(raw.get("difficulty") or "MEDIUM").upper()
    if difficulty not in DIFFICULTIES:
        difficulty = "MEDIUM"
    question = {
        "text": text, "question_type": qtype, "difficulty": difficulty,
        "reference_answer": _clip(raw.get("reference_answer"), 1500),
        "keywords": _str_list(raw.get("keywords"), 10, 60),
        "skills": _str_list(raw.get("skills"), 6, 60),
        "options": [], "correct_option": "",
        "time_limit_seconds": int(min(900, max(30, raw.get("time_limit_seconds") or 180))) if str(
            raw.get("time_limit_seconds") or "180").isdigit() else 180,
    }
    if qtype == "MCQ":
        options = raw.get("options")
        if not isinstance(options, list) or len(options) < 3:
            return None
        cleaned = []
        for index, option in enumerate(options[:6]):
            label = option.get("text") if isinstance(option, dict) else option
            cleaned.append({"id": "abcdef"[index], "text": _clip(label, 300)})
        correct = str(raw.get("correct_option") or "").strip().lower()
        if correct not in {o["id"] for o in cleaned}:
            return None
        question["options"], question["correct_option"] = cleaned, correct
    return question


def normalize_evaluation(raw):
    """Validates a model's evaluation JSON. Raises ValueError when it cannot be trusted."""
    if not isinstance(raw, dict):
        raise ValueError("evaluation is not an object")
    dims_in = raw.get("dimension_scores")
    if not isinstance(dims_in, dict) or not dims_in:
        raise ValueError("missing dimension_scores")
    dims = {d: clamp_score(dims_in.get(d)) for d in DIMENSIONS if d in dims_in}
    if not dims:
        raise ValueError("no known dimensions")
    correctness = str(raw.get("correctness") or "").upper()
    follow_up = _clip(raw.get("follow_up"), 400) or None
    return {
        "dimension_scores": dims,
        "correctness": correctness if correctness in CORRECTNESS else None,
        "relevant_points": _str_list(raw.get("relevant_points")),
        "missing_concepts": _str_list(raw.get("missing_concepts")),
        "strengths": _str_list(raw.get("strengths"), 5),
        "weaknesses": _str_list(raw.get("weaknesses"), 5),
        "explanation": _clip(raw.get("explanation"), 1200),
        "improved_answer": _clip(raw.get("improved_answer"), 1500),
        "learning_recommendations": _str_list(raw.get("learning_recommendations"), 5),
        "follow_up": follow_up if follow_up and len(follow_up) >= 12 else None,
        "model_score": clamp_score(raw.get("score"), default=None) if raw.get("score") is not None else None,
    }


def weighted_score(dimension_scores: dict, weights: dict) -> float:
    """Final score is computed here from configurable weights, never taken on trust from the model."""
    used = {d: float(weights.get(d, 0) or 0) for d in dimension_scores}
    total = sum(w for w in used.values() if w > 0)
    if total <= 0:
        return round(sum(dimension_scores.values()) / len(dimension_scores), 1)
    return round(sum(dimension_scores[d] * w for d, w in used.items() if w > 0) / total, 1)


def correctness_from_score(score: float) -> str:
    return "CORRECT" if score >= 75 else "PARTIAL" if score >= 45 else "INCORRECT"
