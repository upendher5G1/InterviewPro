from django.conf import settings
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsCandidate

from . import presenters, services
from .models import AttemptRound, InterviewAttempt
from .serializers import AnswerSerializer, StartAttemptSerializer


def _handle(func, *args, **kwargs):
    try:
        return func(*args, **kwargs)
    except services.InterviewError as exc:
        from rest_framework.exceptions import APIException

        class E(APIException):
            status_code = exc.status
            default_detail = exc.message
            default_code = exc.code
        raise E({"detail": exc.message, "code": exc.code})


class CandidateInterviewView(APIView):
    permission_classes = [IsAuthenticated, IsCandidate]

    def attempt(self, request, pk):
        try:  # scoped to the caller: someone else's attempt is a 404
            return InterviewAttempt.objects.select_related("role", "role__category").get(
                public_id=pk, candidate=request.user)
        except (InterviewAttempt.DoesNotExist, ValueError):
            raise NotFound()

    def round_try(self, attempt, number):
        ar = (attempt.rounds.filter(round_number=number).order_by("-try_number")
              .filter(state=AttemptRound.State.IN_PROGRESS).first()
              or attempt.rounds.filter(round_number=number).order_by("-try_number").first())
        if ar is None:
            raise NotFound("This round has not been started.")
        return ar


@extend_schema(tags=["interviews"])
class AttemptListCreate(CandidateInterviewView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        qs = InterviewAttempt.objects.filter(candidate=request.user).select_related("role", "role__category")
        return Response([presenters.attempt_detail(a) for a in qs[:50]])

    @extend_schema(request=StartAttemptSerializer, responses={201: dict, 200: dict})
    def post(self, request):
        s = StartAttemptSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        attempt, created = _handle(services.start_attempt, request.user, s.validated_data["role"], request)
        return Response(presenters.attempt_detail(attempt), status=201 if created else 200)


@extend_schema(tags=["interviews"], responses={200: dict})
class AttemptDetail(CandidateInterviewView):
    def get(self, request, pk):
        return Response(presenters.attempt_detail(self.attempt(request, pk)))


@extend_schema(tags=["interviews"], request=None, responses={201: dict, 200: dict})
class RoundStart(CandidateInterviewView):
    retry = False

    def post(self, request, pk, number):
        attempt = self.attempt(request, pk)
        ar, created = _handle(services.start_round, attempt, number, retry=self.retry, request=request)
        return Response(presenters.round_detail(ar), status=201 if created else 200)


class RoundRetry(RoundStart):
    retry = True


@extend_schema(tags=["interviews"], responses={200: dict})
class RoundDetail(CandidateInterviewView):
    def get(self, request, pk, number):
        ar = self.round_try(self.attempt(request, pk), number)
        return Response(presenters.round_detail(ar))


@extend_schema(tags=["interviews"], request=AnswerSerializer, responses={200: dict})
class RoundAnswer(CandidateInterviewView):
    def post(self, request, pk, number):
        attempt = self.attempt(request, pk)
        ar = self.round_try(attempt, number)
        s = AnswerSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        data = dict(s.validated_data)
        ar = _handle(services.submit_answer, ar, data.pop("question"), data, request)
        return Response(presenters.round_detail(ar))


@extend_schema(tags=["interviews"], request=None, responses={200: dict})
class RoundFinish(CandidateInterviewView):
    """Ends the open try early. Unanswered questions score zero, so this normally means the round is failed."""

    def post(self, request, pk, number):
        ar = self.round_try(self.attempt(request, pk), number)
        if ar.state != AttemptRound.State.IN_PROGRESS:
            return Response({"detail": "This round is not open.", "code": "round_closed"}, status=409)
        ar = services.finalize_round(ar, ended_early=True, request=request)
        return Response(presenters.round_detail(ar))


@extend_schema(tags=["interviews"], request=None, responses={200: dict})
class AttemptEnd(CandidateInterviewView):
    def post(self, request, pk):
        attempt = self.attempt(request, pk)
        attempt = _handle(services.end_attempt, attempt, request)
        return Response(presenters.attempt_detail(attempt), status=status.HTTP_200_OK)


MAX_AUDIO_BYTES = 10 * 1024 * 1024
AUDIO_TYPES = {"audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp4", "audio/m4a"}


@extend_schema(tags=["interviews"], responses={200: dict})
class Capabilities(APIView):
    """What this deployment can really do, so the UI never promises a feature that is not wired up."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from services.avatar import avatar_status
        mock = settings.AI_PROVIDER == "mock"
        return Response({
            "ai": {"provider": settings.AI_PROVIDER, "is_real_ai": not mock,
                   "notice": "Answers are scored by an offline heuristic, not AI." if mock else None},
            "speech_to_text": {"provider": settings.STT_PROVIDER, "browser_recognition": settings.STT_PROVIDER == "browser",
                               "server_transcription": settings.STT_PROVIDER != "browser"},
            "text_to_speech": {"provider": settings.TTS_PROVIDER, "browser_synthesis": settings.TTS_PROVIDER == "browser",
                               "server_synthesis": settings.TTS_PROVIDER != "browser"},
            "avatar": avatar_status(),
            "code_execution": {"enabled": settings.CODE_EXECUTOR != "disabled", "executor": settings.CODE_EXECUTOR},
        })


class OpenRoundView(CandidateInterviewView):
    def open_round(self, request, pk, number):
        ar = self.round_try(self.attempt(request, pk), number)
        if ar.state != AttemptRound.State.IN_PROGRESS:
            raise _api_error(409, "This round is not open.", "round_closed")
        return ar


def _api_error(code, message, key):
    from rest_framework.exceptions import APIException

    class E(APIException):
        status_code = code
        default_detail = message
        default_code = key
    return E({"detail": message, "code": key})


@extend_schema(tags=["interviews"], request=dict, responses={200: dict})
class RoundRunCode(OpenRoundView):
    """Try code on the sample tests (or custom input) without submitting it. Hidden tests are never revealed."""
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "code_run"

    def post(self, request, pk, number):
        from services.code_execution import CodeExecutionError, get_executor, run_tests
        ar = self.open_round(request, pk, number)
        q = services.current_question(ar)
        if q is None or str(q.public_id) != str(request.data.get("question")) or q.question_type != "CODING":
            raise _api_error(409, "Run code on the current coding question.", "not_current_question")
        code = request.data.get("code") or ""
        language = request.data.get("language") or q.language
        if not isinstance(code, str) or not code.strip() or len(code) > 20000:
            raise _api_error(400, "Provide code (up to 20,000 characters).", "invalid_code")
        try:
            executor = get_executor()
            stdin = request.data.get("stdin")
            if stdin is not None:
                if not isinstance(stdin, str) or len(stdin) > 65536:
                    raise _api_error(400, "Invalid input.", "invalid_stdin")
                return Response({"custom": executor.run(language=language, code=code, stdin=stdin)})
            return Response({"tests": run_tests(executor, q.test_cases, code, language, include_hidden=False)})
        except CodeExecutionError as exc:
            raise _api_error(503, str(exc), "code_execution_unavailable")


@extend_schema(tags=["interviews"], request=None, responses={200: dict})
class RoundTranscribe(OpenRoundView):
    """Optional server-side speech-to-text. The audio is transcribed and discarded, never stored."""
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    def post(self, request, pk, number):
        from services.speech import SpeechError, get_stt_provider
        self.open_round(request, pk, number)
        try:
            provider = get_stt_provider()
        except SpeechError as exc:
            raise _api_error(503, str(exc), "speech_unavailable")
        if provider is None:
            raise _api_error(501, "Server transcription is not configured. Use your browser's speech recognition.",
                             "stt_not_configured")
        audio = request.FILES.get("audio")
        if audio is None or audio.size == 0 or audio.size > MAX_AUDIO_BYTES:
            raise _api_error(400, "Send an audio file up to 10 MB in the 'audio' field.", "invalid_audio")
        content_type = (audio.content_type or "").split(";")[0].lower()
        if content_type not in AUDIO_TYPES:
            raise _api_error(400, "Unsupported audio type.", "invalid_audio")
        try:
            result = provider.transcribe(audio=audio.read(), filename=audio.name or "answer.webm",
                                         content_type=content_type, language=str(request.data.get("language", ""))[:10])
        except SpeechError as exc:
            raise _api_error(503, str(exc), "speech_unavailable")
        return Response({"text": result["text"], "language": result["language"], "source": "PROVIDER_STT"})


@extend_schema(tags=["interviews"], responses={200: bytes})
class RoundSpeech(OpenRoundView):
    """Optional server-side text-to-speech for the current question only (no arbitrary text)."""
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai"

    def get(self, request, pk, number):
        from services.speech import SpeechError, get_tts_provider
        ar = self.open_round(request, pk, number)
        q = services.current_question(ar)
        try:
            provider = get_tts_provider()
        except SpeechError as exc:
            raise _api_error(503, str(exc), "speech_unavailable")
        if provider is None:
            raise _api_error(501, "Server speech is not configured. Use your browser's speech synthesis.",
                             "tts_not_configured")
        if q is None:
            raise _api_error(404, "No current question.", "no_question")
        try:
            audio, content_type = provider.synthesize(text=q.text[:1000])
        except SpeechError as exc:
            raise _api_error(503, str(exc), "speech_unavailable")
        return HttpResponse(audio, content_type=content_type)
