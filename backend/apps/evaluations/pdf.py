"""PDF rendering of a report with reportlab. Every dynamic string is escaped: candidate text must never be
interpreted as reportlab markup."""
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

STYLES = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=STYLES["BodyText"], fontSize=9, leading=12)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8, leading=10, textColor=colors.HexColor("#555555"))
H1 = ParagraphStyle("h1", parent=STYLES["Title"], fontSize=18, alignment=0)
H2 = ParagraphStyle("h2", parent=STYLES["Heading2"], fontSize=12, spaceBefore=10)
H3 = ParagraphStyle("h3", parent=STYLES["Heading3"], fontSize=10)


def P(text, style=BODY, limit=1500):
    text = str(text or "")
    if len(text) > limit:
        text = text[:limit] + "…"
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def _bullets(title, items):
    if not items:
        return []
    return [P(title, H3)] + [P(f"• {i}") for i in items[:8]]


def render_report_pdf(report) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=f"Interview report - {report['role']}",
                            author="InterviewPro AI")
    story = [P("Interview report", H1),
             P(f"{report['role']}  |  {report['candidate']}  |  {report['experience_level'].title()} level", BODY),
             P(f"Started {str(report['started_at'])[:10]}  |  Status: {report['status']}", SMALL), Spacer(1, 6)]
    final = report["final"]
    if final:
        story += [P(f"Overall score: {final['overall_score']}%  ({'Passed all rounds' if final['passed'] else 'Not passed'})", H2),
                  P(final["summary"])]
        story += _bullets("Strengths", final["strengths"]) + _bullets("Areas to improve", final["areas_to_improve"])
    rows = [["Round", "Result", "Best score", "Pass mark", "Tries"]]
    for r in report["rounds"]:
        rows.append([f"{r['round_number']}. {r['title']}", r["state"], "-" if r["best_score"] is None else f"{r['best_score']}%",
                     f"{r['passing_score']}%", str(len(r["tries"]))])
    table = Table([[P(c, SMALL if i else BODY) for c in row] for i, row in enumerate(rows)],
                  colWidths=[70 * mm, 28 * mm, 25 * mm, 25 * mm, 18 * mm])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8eefc")),
                               ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c8c8c8")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [Spacer(1, 8), table]
    if report["comparison"]:
        story += [P("Compared with the previous attempt", H2)]
        for c in report["comparison"]["rounds"]:
            if c["change"] is not None:
                story.append(P(f"Round {c['round_number']}: {c['previous']}% -> {c['current']}% ({c['change']:+})"))
    for r in report["rounds"]:
        if not r["questions"] and not r["evaluation"]:
            continue
        story.append(P(f"Round {r['round_number']}: {r['title']}", H2))
        ev = r["evaluation"]
        if ev:
            story += [P(f"Score {ev['score']}%  |  {'Passed' if ev['passed'] else 'Not passed'}  |  Evaluator: {ev['evaluator']}", SMALL),
                      P(ev["summary"])]
            story += _bullets("Strengths", ev["strengths"]) + _bullets("Weaknesses", ev["weaknesses"])
        for q in r["questions"]:
            block = [P(f"Q{q['order']}. {q['text']}", H3, 600)]
            if not q["answered"]:
                block.append(P("Not answered.", SMALL))
            else:
                given = q["answer_text"] or q["code"] or (f"Option {q['selected_option']}" if q["selected_option"] else "")
                label = "Skipped" if q["skipped"] else "Timed out" if q["timed_out"] else "Answer"
                block.append(P(f"{label}: {given}", BODY, 900))
                score = f"Score: {q['final_score']}%" + (" (adjusted by a reviewer)" if q["overridden"] else "")
                block.append(P(score + f"  |  {q['feedback']['evaluator']}", SMALL))
                if q["feedback"]["explanation"]:
                    block.append(P(q["feedback"]["explanation"], SMALL, 600))
                if q.get("override"):
                    block.append(P(f"Reviewer note: {q['override']['reason']}", SMALL, 400))
            story.append(KeepTogether(block + [Spacer(1, 4)]))
    if report["study_plan"]:
        story += [P("Suggested topics to study", H2)] + [P(f"• {t}") for t in report["study_plan"]]
    story += [Spacer(1, 10), P(report["evaluation_basis"], SMALL)]
    doc.build(story)
    return buf.getvalue()
