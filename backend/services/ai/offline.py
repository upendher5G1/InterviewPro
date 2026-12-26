"""Offline service used when AI_PROVIDER=mock.

IMPORTANT: this is NOT AI. It is a deterministic keyword/structure heuristic and a template question generator so the
whole interview flow can be developed and tested without any API key. Every result it produces is labelled
`heuristic-offline (not AI)` and the UI shows that label. Configure a real provider for real evaluation.
"""
import random
import re

from .schema import DIFFICULTIES

LABEL = "heuristic-offline (not AI)"
STOP = set("""the and for with that this from your you are was were have has had not but can will would should could
what when where which while about into than then them they their there these those been being also such over under
more most some any each other our out use used using how why who whom its it's his her him she him one two""".split())
TECH_VOCAB = ["python", "django", "flask", "fastapi", "java", "spring", "react", "javascript", "typescript", "node",
              "sql", "postgresql", "mysql", "mongodb", "redis", "docker", "kubernetes", "aws", "azure", "git", "linux",
              "rest", "api", "celery", "tailwind", "html", "css", "pandas", "numpy", "selenium", "excel", "tableau",
              "power bi", "machine learning", "gis", "qgis", "tally", "seo", "crm"]
PROJECT_HINTS = ("built", "developed", "implemented", "designed", "created", "engineered", "project", "led", "managed")
EDU_HINTS = ("b.tech", "b.e", "bachelor", "master", "m.tech", "degree", "university", "college", "diploma", "mba")


def tokens(text: str) -> set[str]:
    out = set()
    for word in re.findall(r"[a-z][a-z0-9+#.]{2,}", (text or "").lower()):
        if word in STOP:
            continue
        for suffix in ("ing", "ed", "es", "s"):
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word[: -len(suffix)]
                break
        out.add(word)
    return out


class OfflineService:
    is_mock = True
    label = LABEL

    # ---- generation ----------------------------------------------------------------------------------
    TECH_TEMPLATES = {
        "EASY": ["Explain {s} in your own words and where it fits in the day-to-day work of a {r}.",
                 "What are the key terms and basic building blocks someone must know to work with {s} as a {r}?",
                 "Give a simple, real example of how you would use {s} in a {r} role."],
        "MEDIUM": ["Describe a realistic problem you could run into with {s} as a {r}, and how you would diagnose and fix it.",
                   "What are common mistakes people make with {s}, and how would you avoid or catch them?",
                   "How would you test and verify that your work involving {s} is correct and reliable?"],
        "HARD": ["How would you design, scale and secure a production solution that depends heavily on {s}? Discuss the trade-offs.",
                 "Compare two different approaches to a hard problem involving {s}. Which would you choose and why?",
                 "Describe how you would investigate and fix a serious production incident related to {s}."],
    }
    PRACTICAL_TEMPLATES = {
        "EASY": ["Practical task: outline the steps you would follow to complete a basic piece of work involving {s}.",
                 "Practical task: list the inputs, steps and checks for a routine {s} task and explain why each matters."],
        "MEDIUM": ["Practical task: walk through how you would approach a realistic assignment involving {s}: steps, checks and what could go wrong.",
                   "Scenario ({r}): a deadline is tight and the work involves {s}. Explain how you would plan, execute and verify it."],
        "HARD": ["Scenario ({r}): something important involving {s} has failed and stakeholders are waiting. Describe how you would respond, investigate and prevent it recurring.",
                 "Practical task: design an end-to-end approach for a demanding project built around {s}, including risks and measures of success."],
    }
    HR_THEMES = ["teamwork", "adaptability", "communication", "time management", "working under pressure", "integrity",
                 "learning from failure", "taking initiative", "customer focus", "resolving conflict", "receiving feedback",
                 "motivation", "work-life balance", "professional behaviour", "career growth"]
    MANAGERIAL_THEMES = ["delegation", "decision-making with limited data", "prioritisation", "stakeholder management",
                         "risk management", "coaching a colleague", "ownership of a result", "process improvement",
                         "managing a deadline slip", "building team collaboration", "handling a difficult conversation",
                         "balancing quality and speed"]
    BEHAVIOURAL = ["Tell me about a time when {s} was critical. What was the situation, what did you do, and what was the result?",
                   "Describe a challenge involving {s} and what you would do differently today.",
                   "How do you approach {s} in practice? Give a specific example."]

    def generate_questions(self, spec: dict) -> list[dict]:
        if spec["round_type"] == "RESUME":
            return self._resume_questions(spec)
        exclude = {t.strip().lower() for t in spec.get("exclude", [])}
        round_type = spec["round_type"]
        if round_type in ("HR", "MANAGERIAL"):
            topics = self.HR_THEMES if round_type == "HR" else self.MANAGERIAL_THEMES
            templates = {d: self.BEHAVIOURAL for d in DIFFICULTIES}
        elif round_type == "CODING":
            topics = spec.get("skills") or ["the core responsibilities of this role"]
            templates = self.PRACTICAL_TEMPLATES
        else:
            topics = spec.get("skills") or ["the core responsibilities of this role"]
            templates = self.TECH_TEMPLATES
        questions, seen = [], set()
        for difficulty, n in spec["difficulty_mix"].items():
            produced = 0
            for template_index in range(max(len(v) for v in templates.values())):
                for topic in topics:
                    if produced >= n:
                        break
                    options = templates[difficulty]
                    template = options[template_index % len(options)]
                    q = self._template_question(template, topic, spec["role"], difficulty)
                    q["question_type"] = "TASK" if round_type == "CODING" else "WRITTEN"
                    key = q["text"].strip().lower()
                    if key in exclude or key in seen:
                        continue
                    seen.add(key)
                    questions.append(q)
                    produced += 1
        return questions

    @staticmethod
    def _template_question(template, skill, role, difficulty):
        return {
            "text": template.format(s=skill, r=role), "question_type": "WRITTEN", "difficulty": difficulty,
            "reference_answer": f"A strong answer defines {skill} clearly, gives a concrete example, covers trade-offs "
                                "and testing, and is structured.",
            "keywords": sorted(tokens(skill))[:6], "skills": [skill], "options": [], "correct_option": "",
            "time_limit_seconds": 240 if difficulty != "EASY" else 180,
        }

    def _resume_questions(self, spec):
        text = spec.get("resume_text") or ""
        lines = [l.strip(" -•\t") for l in text.splitlines() if 25 <= len(l.strip()) <= 400]
        projects = [l for l in lines if any(h in l.lower() for h in PROJECT_HINTS)]
        education = [l for l in lines if any(h in l.lower() for h in EDU_HINTS)]
        found = [t for t in TECH_VOCAB if re.search(rf"\b{re.escape(t)}\b", text.lower())]
        pool = []
        for line in projects[:6]:
            pool.append((f'Your resume says: "{line[:150]}". What was your personal contribution, and what was the '
                         "hardest technical decision you made?", "MEDIUM", sorted(tokens(line))[:6]))
            pool.append((f'On the point "{line[:110]}", what would you do differently if you rebuilt it today, and why?',
                         "HARD", sorted(tokens(line))[:6]))
        for tech in found[:6]:
            pool.append((f"Your resume lists {tech}. Describe where you used it in practice and one thing that went "
                         "wrong and how you fixed it.", "MEDIUM", [tech]))
        for line in education[:2]:
            pool.append((f'You list: "{line[:120]}". How did your education prepare you for the {spec["role"]} role?',
                         "EASY", sorted(tokens(line))[:5]))
        specific_count = len(pool)
        pool += [
            ("Walk me through your resume in two minutes, focusing on what is most relevant to this role.", "EASY", []),
            ("Which item on your resume are you most proud of, and what did you learn from it?", "EASY", []),
            ("Which skill on your resume is your weakest, and how are you improving it?", "MEDIUM", []),
            ("Describe a time you had to learn a new technology quickly for a project on your resume.", "MEDIUM", []),
            ("If an interviewer challenged the accuracy of one claim on your resume, which one would you be most "
             "ready to defend in depth, and how?", "HARD", []),
            ("What is the most important thing a reader should take away from your resume, and is it clearly visible?",
             "EASY", []),
            ("Which project or experience on your resume best shows how you work in a team, and what was your role?",
             "MEDIUM", []),
            ("Pick one achievement on your resume and explain how you would measure its impact.", "MEDIUM", []),
            ("Which entry on your resume involved the most ambiguity, and how did you decide what to do?", "MEDIUM", []),
            ("What would you remove or add to your resume to better match this role, and why?", "EASY", []),
            ("Describe a mistake connected to something on your resume and what you changed afterwards.", "MEDIUM", []),
            ("Choose the most technically difficult item on your resume and explain it to a non-technical person.",
             "HARD", []),
            ("Where on your resume did you take the most initiative, and what did you do beyond what was asked?",
             "MEDIUM", []),
        ]
        specific, generic = pool[:specific_count], pool[specific_count:]
        random.shuffle(specific)  # resume-specific questions always come first, generic ones only fill the rest
        random.shuffle(generic)
        pool = specific + generic
        excluded = {t.strip().lower() for t in spec.get("exclude", [])}
        seen, out = set(), []
        for text_, difficulty, keywords in pool:
            if text_ in seen or text_.strip().lower() in excluded:
                continue
            seen.add(text_)
            out.append({"text": text_, "question_type": "WRITTEN", "difficulty": difficulty,
                        "reference_answer": "", "keywords": keywords, "skills": [], "options": [],
                        "correct_option": "", "time_limit_seconds": 240})
            if len(out) >= spec["count"]:
                break
        return out

    # ---- evaluation ----------------------------------------------------------------------------------
    def evaluate_answer(self, *, question: dict, answer_text: str, weights: dict, experience_level: str,
                        allow_follow_up: bool) -> dict:
        words = answer_text.split()
        n_words = len(words)
        ref_tokens = {t.lower() for t in question.get("keywords") or []} or tokens(question.get("reference_answer") or "")
        ref_tokens = {t for t in ref_tokens if t}
        answer_tokens = tokens(answer_text)
        matched = sorted(t for t in ref_tokens if t in answer_tokens or any(a.startswith(t) or t.startswith(a)
                                                                            for a in answer_tokens if len(a) >= 5))
        coverage = (len(matched) / len(ref_tokens)) if ref_tokens else None
        missing = sorted(ref_tokens - set(matched))
        q_overlap = len(tokens(question["text"]) & answer_tokens) / max(1, len(tokens(question["text"])))

        expected = 45 if question.get("difficulty") == "EASY" else 70 if question.get("difficulty") == "MEDIUM" else 95
        completeness = min(1.0, n_words / expected) if n_words >= 5 else 0.0
        sentences = [s for s in re.split(r"[.!?\n]+", answer_text) if len(s.split()) >= 3]
        clarity = 40 + (25 if len(sentences) >= 2 else 0) + (20 if 8 <= (n_words / max(1, len(sentences))) <= 32 else 0)
        specificity = (any(c.isdigit() for c in answer_text)) + any(
            m in answer_text.lower() for m in ("for example", "e.g.", "because", "result", "instead", "trade-off"))
        technical = (coverage * 100) if coverage is not None else (completeness * 60 + specificity * 15)
        dims = {
            "technical_correctness": min(100, technical),
            "problem_solving": min(100, 35 + completeness * 40 + specificity * 12),
            "communication_clarity": min(100, clarity) if n_words >= 5 else 0,
            "relevance": min(100, (coverage * 70 if coverage is not None else 40) + q_overlap * 60),
            "practical_understanding": min(100, 30 + specificity * 25 + completeness * 35),
            "answer_completeness": completeness * 100,
        }
        dims = {k: round(v, 1) for k, v in dims.items()}
        avg = sum(dims.values()) / len(dims)
        strengths, weaknesses = [], []
        if coverage is not None and coverage >= 0.6:
            strengths.append("Covers most of the expected key concepts.")
        if completeness >= 0.8:
            strengths.append("Answer is detailed enough for this difficulty.")
        if specificity >= 1:
            strengths.append("Uses concrete details or reasoning.")
        if coverage is not None and coverage < 0.4:
            weaknesses.append("Misses several expected key concepts.")
        if completeness < 0.5:
            weaknesses.append("Answer is brief for this question.")
        if specificity == 0:
            weaknesses.append("Lacks concrete examples, numbers or reasoning.")
        follow_up = None
        if allow_follow_up and (n_words < 20 or (coverage is not None and coverage < 0.4)):
            follow_up = (f"Can you expand on how {missing[0]} applies here?" if missing
                         else "Can you give a concrete example from your own experience to support that?")
        explanation = (f"Heuristic score: {round(avg)}%. "
                       + (f"Matched {len(matched)} of {len(ref_tokens)} expected concepts. " if ref_tokens else
                          "No reference concepts were available, so structure and detail were scored. ")
                       + f"Answer length: {n_words} words (expected about {expected}).")
        return {
            "dimension_scores": dims, "correctness": None,
            "relevant_points": matched[:8], "missing_concepts": missing[:6], "strengths": strengths,
            "weaknesses": weaknesses, "explanation": explanation,
            "improved_answer": question.get("reference_answer") or "", "follow_up": follow_up, "model_score": None,
            "learning_recommendations": [f"Review: {m}" for m in missing[:4]],
            "evaluator": LABEL, "confidence": "low",
        }

    def summarize_round(self, *, round_title: str, score: float, passed: bool, answers: list[dict]) -> dict:
        weak = [m for a in answers for m in a["missing"]][:8]
        top = sorted(answers, key=lambda a: -a["score"])[:2]
        low = sorted(answers, key=lambda a: a["score"])[:2]
        return {
            "summary": (f"{round_title}: scored {score}% across {len(answers)} questions and "
                        f"{'passed' if passed else 'did not reach the passing score'}. This is an automatic "
                        "heuristic summary, not an AI-written assessment."),
            "strengths": [f"Stronger answer: {a['question'][:90]}" for a in top if a["score"] >= 60],
            "weaknesses": [f"Weaker answer: {a['question'][:90]}" for a in low if a["score"] < 60],
            "recommended_topics": list(dict.fromkeys(weak))[:8], "evaluator": LABEL,
        }
