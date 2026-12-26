import json
from unittest import mock

import httpx
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

from apps.ai_interviewer.services import ensure_default_config
from apps.common.testing import BaseAPITestCase, client_for, make_user
from apps.interviews import services
from apps.interviews.models import AttemptQuestion, AttemptRound
from apps.interviews.tests import give_resume, scoring
from apps.job_roles.models import JobRole
from apps.job_roles.seeding import seed_job_roles
from apps.question_bank.seeding import seed_question_bank
from services.code_execution import CodeExecutionDisabled, CodeExecutionError, get_executor
from services.code_execution.base import Executor
from services.code_execution.grading import grade_submission, run_tests
from services.code_execution.judge0 import Judge0Executor
from services.code_execution.sandbox_client import SandboxExecutor
from services.speech import SpeechError, get_stt_provider, get_tts_provider
from services.speech.openai_compatible import OpenAICompatibleSTT, OpenAICompatibleTTS


class ExecutorClientTests(SimpleTestCase):
    def test_sandbox_client_sends_token_and_parses(self):
        seen = {}

        def handler(request):
            seen["auth"], seen["body"] = request.headers["authorization"], json.loads(request.content)
            return httpx.Response(200, json={"status": "ok", "stdout": "42\n", "stderr": "", "time_ms": 7})

        ex = SandboxExecutor(url="http://sandbox", token="tok", transport=httpx.MockTransport(handler))
        out = ex.run(language="python", code="print(42)", stdin="x")
        self.assertEqual(out["stdout"], "42\n")
        self.assertEqual(seen["auth"], "Bearer tok")
        self.assertEqual(seen["body"]["stdin"], "x")

    def test_sandbox_client_errors_are_clean(self):
        for status in (429, 500):
            ex = SandboxExecutor(url="http://s", token="t",
                                 transport=httpx.MockTransport(lambda r, s=status: httpx.Response(s)))
            with self.assertRaises(CodeExecutionError):
                ex.run(language="python", code="1")
        ex = SandboxExecutor(url="http://s", token="t", transport=httpx.MockTransport(lambda r: httpx.Response(200, text="no")))
        with self.assertRaises(CodeExecutionError):
            ex.run(language="python", code="1")
        with self.assertRaises(CodeExecutionError):
            ex.run(language="ruby", code="1")
        with self.assertRaises(CodeExecutionError):
            SandboxExecutor(url="http://s", token="")

    def test_judge0_maps_statuses(self):
        def make(status_id, **extra):
            body = {"status": {"id": status_id}, "stdout": "ok\n", "time": "0.01", **extra}
            return Judge0Executor(url="http://j0", api_key="k", transport=httpx.MockTransport(
                lambda r: httpx.Response(200, json=body)))
        self.assertEqual(make(3).run(language="python", code="x")["status"], "ok")
        self.assertEqual(make(5).run(language="python", code="x")["status"], "timeout")
        self.assertEqual(make(6, compile_output="boom").run(language="python", code="x")["status"], "compile_error")
        self.assertEqual(make(11).run(language="python", code="x")["status"], "runtime_error")
        with self.assertRaises(CodeExecutionError):
            make(13).run(language="python", code="x")

    @override_settings(CODE_EXECUTOR="disabled")
    def test_disabled_executor_raises(self):
        with self.assertRaises(CodeExecutionDisabled):
            get_executor()

    @override_settings(CODE_EXECUTOR="sandbox", SANDBOX_TOKEN="abc", SANDBOX_URL="http://s")
    def test_factory_builds_sandbox(self):
        self.assertEqual(get_executor().name, "sandbox")

    @override_settings(CODE_EXECUTOR="nonsense")
    def test_unknown_executor(self):
        with self.assertRaises(CodeExecutionError):
            get_executor()


class FakeExecutor(Executor):
    """Returns the right output only when the code contains RIGHT."""
    name = "fake"
    languages = ("python",)

    def __init__(self, answers):
        self.answers = answers

    def run(self, *, language, code, stdin="", time_limit=5):
        if "BOOM" in code:
            return {"status": "runtime_error", "stdout": "", "stderr": "Traceback", "time_ms": 1}
        return {"status": "ok", "stdout": self.answers[stdin] if "RIGHT" in code else "wrong", "stderr": "", "time_ms": 1}


class GradingTests(SimpleTestCase):
    cases = [{"input": "1", "expected": "one", "hidden": False}, {"input": "2", "expected": "two", "hidden": True},
             {"input": "3", "expected": "three\n", "hidden": True}]
    fake = FakeExecutor({"1": "one", "2": "two  \n", "3": "three"})

    def test_run_tests_hides_hidden_details(self):
        results = run_tests(self.fake, self.cases, "RIGHT", "python")
        self.assertTrue(all(r["passed"] for r in results))
        self.assertIn("expected", results[0])
        self.assertNotIn("expected", results[1])
        self.assertNotIn("input", results[2])
        self.assertEqual(len(run_tests(self.fake, self.cases, "RIGHT", "python", include_hidden=False)), 1)

    def test_score_is_share_of_tests(self):
        q = mock.Mock(test_cases=self.cases)
        with mock.patch("services.code_execution.get_executor", return_value=self.fake):
            self.assertEqual(grade_submission(q, "RIGHT", "python")[0], 100.0)
            score, ev = grade_submission(q, "nothing", "python")
            self.assertEqual((score, ev["correctness"]), (0.0, "INCORRECT"))
            self.assertEqual(grade_submission(q, "BOOM", "python")[0], 0.0)


class SpeechClientTests(SimpleTestCase):
    def test_stt_posts_multipart_and_parses(self):
        seen = {}

        def handler(request):
            seen["auth"], seen["ct"] = request.headers["authorization"], request.headers["content-type"]
            return httpx.Response(200, json={"text": " hello world ", "language": "en"})

        stt = OpenAICompatibleSTT(api_key="k", base_url="https://x/v1", model="whisper-1",
                                  transport=httpx.MockTransport(handler))
        out = stt.transcribe(audio=b"abc", filename="a.webm", content_type="audio/webm", language="en")
        self.assertEqual(out["text"], "hello world")
        self.assertIn("multipart/form-data", seen["ct"])
        self.assertEqual(seen["auth"], "Bearer k")

    def test_tts_returns_audio_and_errors_are_wrapped(self):
        tts = OpenAICompatibleTTS(api_key="k", base_url="https://x/v1", model="tts-1", voice="alloy",
                                  transport=httpx.MockTransport(lambda r: httpx.Response(200, content=b"MP3")))
        self.assertEqual(tts.synthesize(text="hi"), (b"MP3", "audio/mpeg"))
        bad = OpenAICompatibleTTS(api_key="k", base_url="https://x/v1", model="m", voice="v",
                                  transport=httpx.MockTransport(lambda r: httpx.Response(401)))
        with self.assertRaises(SpeechError):
            bad.synthesize(text="hi")

    def test_browser_default_means_no_server_provider(self):
        with override_settings(STT_PROVIDER="browser", TTS_PROVIDER="browser"):
            self.assertIsNone(get_stt_provider())
            self.assertIsNone(get_tts_provider())
        with override_settings(STT_PROVIDER="bogus"):
            with self.assertRaises(SpeechError):
                get_stt_provider()


class InterviewE2ETests(BaseAPITestCase):
    @classmethod
    def setUpTestData(cls):
        seed_job_roles()
        seed_question_bank()
        services.ensure_default_template()
        ensure_default_config()
        cls.role = JobRole.objects.filter(category__code="IT").first()

    def setUp(self):
        super().setUp()
        self.user = make_user("e@example.com")
        give_resume(self.user)
        self.c = client_for(self.user)
        self.attempt_id = self.c.post("/api/v1/interviews/", {"role": str(self.role.public_id)}, format="json").json()["id"]

    def u(self, tail):
        return f"/api/v1/interviews/{self.attempt_id}/{tail}"

    def pass_rounds(self, upto):
        for n in range(1, upto + 1):
            data = self.c.post(self.u(f"rounds/{n}/start/")).json()
            with scoring(90.0):
                while data.get("current_question"):
                    q = data["current_question"]
                    body = ({"question": q["id"], "selected_option": AttemptQuestion.objects.get(public_id=q["id"]).correct_option}
                            if q["question_type"] == "MCQ" else {"question": q["id"], "answer_text": "A solid answer."})
                    data = self.c.post(self.u(f"rounds/{n}/answers/"), body, format="json").json()

    def test_capabilities_are_honest(self):
        data = self.c.get("/api/v1/interviews/capabilities/").json()
        self.assertFalse(data["avatar"]["integrated"])
        self.assertIn("No avatar provider", data["avatar"]["message"])
        self.assertFalse(data["ai"]["is_real_ai"])
        self.assertFalse(data["code_execution"]["enabled"])
        self.assertEqual(client_for(make_user("x@example.com")).get("/api/v1/interviews/capabilities/").status_code, 200)
        from rest_framework.test import APIClient
        self.assertEqual(APIClient().get("/api/v1/interviews/capabilities/").status_code, 401)

    def test_speech_endpoints_not_configured_by_default(self):
        self.c.post(self.u("rounds/1/start/"))
        r = self.c.get(self.u("rounds/1/speech/"))
        self.assertEqual((r.status_code, r.json()["code"]), (501, "tts_not_configured"))
        r = self.c.post(self.u("rounds/1/transcribe/"), {"audio": SimpleUploadedFile("a.webm", b"x", "audio/webm")})
        self.assertEqual((r.status_code, r.json()["code"]), (501, "stt_not_configured"))

    def test_transcribe_and_speech_with_mock_providers(self):
        self.c.post(self.u("rounds/1/start/"))

        class STT:
            def transcribe(self, **kw):
                return {"text": "spoken answer", "language": "en"}

        class TTS:
            def synthesize(self, *, text):
                return b"AUDIO", "audio/mpeg"

        with mock.patch("services.speech.get_stt_provider", return_value=STT()):
            ok = self.c.post(self.u("rounds/1/transcribe/"), {"audio": SimpleUploadedFile("a.webm", b"x", "audio/webm")})
            self.assertEqual(ok.json()["text"], "spoken answer")
            bad = self.c.post(self.u("rounds/1/transcribe/"), {"audio": SimpleUploadedFile("a.exe", b"x", "application/x-msdownload")})
            self.assertEqual(bad.status_code, 400)
            self.assertEqual(self.c.post(self.u("rounds/1/transcribe/")).status_code, 400)
        with mock.patch("services.speech.get_tts_provider", return_value=TTS()):
            r = self.c.get(self.u("rounds/1/speech/"))
            self.assertEqual((r.status_code, r.content, r["Content-Type"]), (200, b"AUDIO", "audio/mpeg"))

    def test_voice_answer_stores_transcript_source(self):
        q = self.c.post(self.u("rounds/1/start/")).json()["current_question"]
        with scoring(90.0):
            self.c.post(self.u("rounds/1/answers/"), {"question": q["id"], "answer_text": "spoken", "input_mode": "VOICE",
                                                       "transcript_source": "BROWSER_STT"}, format="json")
        answer = AttemptQuestion.objects.get(public_id=q["id"]).answer
        self.assertEqual((answer.input_mode, answer.transcript.source), ("VOICE", "BROWSER_STT"))

    def test_other_users_cannot_use_speech_or_run_code(self):
        self.c.post(self.u("rounds/1/start/"))
        other = client_for(make_user("o@example.com"))
        for tail, method in (("rounds/1/speech/", other.get), ("rounds/1/run-code/", other.post),
                             ("rounds/1/transcribe/", other.post)):
            self.assertEqual(method(self.u(tail)).status_code, 404)

    @override_settings(CODE_EXECUTOR="sandbox", SANDBOX_TOKEN="t")
    def test_coding_question_is_graded_by_tests_and_hidden_tests_stay_hidden(self):
        self.pass_rounds(2)
        # make round 3 contain a coding question
        self.c.post(self.u("rounds/3/start/"))
        ar = AttemptRound.objects.get(attempt__public_id=self.attempt_id, round_number=3)
        coding = ar.questions.filter(question_type="CODING").first()
        self.assertIsNotNone(coding, "executor enabled -> coding questions are eligible")
        answers = {t["input"]: t["expected"] for t in coding.test_cases}
        fake = FakeExecutor(answers)
        # advance until the coding question is current
        for q in ar.questions.order_by("order"):
            if q == coding:
                break
            with scoring(50.0):
                body = ({"question": str(q.public_id), "selected_option": q.correct_option} if q.question_type == "MCQ"
                        else {"question": str(q.public_id), "answer_text": "x"})
                self.c.post(self.u("rounds/3/answers/"), body, format="json")
        with mock.patch("services.code_execution.get_executor", return_value=fake):
            run = self.c.post(self.u("rounds/3/run-code/"), {"question": str(coding.public_id), "code": "RIGHT"},
                              format="json")
            self.assertEqual(run.status_code, 200, run.content)
            self.assertTrue(all(not t["hidden"] for t in run.json()["tests"]))
            self.assertNotIn("expected", json.dumps([t for t in run.json()["tests"] if t["hidden"]]))
            wrong_q = self.c.post(self.u("rounds/3/run-code/"), {"question": "00000000-0000-0000-0000-000000000000",
                                                                  "code": "RIGHT"}, format="json")
            self.assertEqual(wrong_q.status_code, 409)
            sub = self.c.post(self.u("rounds/3/answers/"), {"question": str(coding.public_id), "code": "RIGHT",
                                                             "language": "python"}, format="json")
            self.assertEqual(sub.status_code, 200, sub.content)
        coding.refresh_from_db()
        self.assertEqual(float(coding.answer.score), 100.0)
        self.assertEqual(coding.answer.code, "RIGHT")

    @override_settings(CODE_EXECUTOR="sandbox", SANDBOX_TOKEN="t")
    def test_sandbox_outage_does_not_consume_the_question(self):
        self.pass_rounds(2)
        self.c.post(self.u("rounds/3/start/"))
        ar = AttemptRound.objects.get(attempt__public_id=self.attempt_id, round_number=3)
        coding = ar.questions.filter(question_type="CODING").first()
        for q in ar.questions.order_by("order"):
            if q == coding:
                break
            with scoring(50.0):
                body = ({"question": str(q.public_id), "selected_option": q.correct_option} if q.question_type == "MCQ"
                        else {"question": str(q.public_id), "answer_text": "x"})
                self.c.post(self.u("rounds/3/answers/"), body, format="json")
        down = SandboxExecutor(url="http://s", token="t", transport=httpx.MockTransport(lambda r: httpx.Response(500)))
        with mock.patch("services.code_execution.get_executor", return_value=down):
            r = self.c.post(self.u("rounds/3/answers/"), {"question": str(coding.public_id), "code": "print(1)",
                                                           "language": "python"}, format="json")
        self.assertEqual((r.status_code, r.json()["code"]), (503, "code_execution_unavailable"))
        self.assertFalse(hasattr(AttemptQuestion.objects.get(pk=coding.pk), "answer"))

    def test_run_code_unavailable_when_disabled(self):
        self.c.post(self.u("rounds/1/start/"))
        q = self.c.get(self.u("rounds/1/")).json()["current_question"]
        r = self.c.post(self.u("rounds/1/run-code/"), {"question": q["id"], "code": "print(1)"}, format="json")
        self.assertEqual(r.status_code, 409)  # not a coding question
