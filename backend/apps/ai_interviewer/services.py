"""Persona configuration and the logged conversation for an AI-led round."""
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction

from .models import AIConversation, AIInterviewConfig, AIMessage


def publish(attempt_public_id, payload):
    """Push an event to the attempt's WebSocket group once the surrounding transaction has committed."""
    def send():
        try:
            async_to_sync(get_channel_layer().group_send)(f"attempt_{attempt_public_id}",
                                                          {"type": "interview.event", "payload": payload})
        except Exception:  # the REST flow is the source of truth; a missed push is never fatal
            pass
    transaction.on_commit(send)


def ensure_default_config():
    config = AIInterviewConfig.objects.filter(is_default=True, role=None).first()
    if config is None:
        config = AIInterviewConfig.objects.create(name="Default interviewer", is_default=True)
    return config


def get_config(role):
    return (AIInterviewConfig.objects.filter(role=role, is_active=True).first()
            or AIInterviewConfig.objects.filter(is_default=True, is_active=True).first()
            or ensure_default_config())


def _snapshot(config):
    return {"persona_name": config.persona_name, "tone": config.tone, "follow_ups_enabled": config.follow_ups_enabled,
            "voice_enabled": config.voice_enabled}


def open_conversation(attempt_round, candidate_name=""):
    attempt = attempt_round.attempt
    config = get_config(attempt.role)
    conversation = AIConversation.objects.create(attempt_round=attempt_round, config=_snapshot(config))
    intro = config.intro_template.format(candidate=candidate_name or "there", persona=config.persona_name,
                                         round=attempt_round.title, role=attempt.role.name)
    AIMessage.objects.create(conversation=conversation, sender=AIMessage.Sender.AI, kind=AIMessage.Kind.INTRO,
                             content=intro)
    return conversation


def follow_ups_enabled(attempt_round):
    conversation = getattr(attempt_round, "conversation", None)
    return bool(conversation.config.get("follow_ups_enabled", True)) if conversation else True


def log(attempt_round, sender, kind, content, question=None):
    conversation = getattr(attempt_round, "conversation", None)
    if conversation is None:
        return None
    message = AIMessage.objects.create(conversation=conversation, sender=sender, kind=kind, content=content[:6000],
                                       attempt_question=question)
    if sender != AIMessage.Sender.CANDIDATE:
        publish(attempt_round.attempt.public_id, {"type": "message", "round": attempt_round.round_number,
                                                  "sender": sender, "kind": kind, "content": message.content})
    return message


def close_conversation(attempt_round, candidate_name=""):
    conversation = getattr(attempt_round, "conversation", None)
    if conversation is None or conversation.status == AIConversation.Status.ENDED:
        return
    config = get_config(attempt_round.attempt.role)
    log(attempt_round, AIMessage.Sender.AI, AIMessage.Kind.OUTRO,
        config.outro_template.format(candidate=candidate_name or "there"))
    conversation.status = AIConversation.Status.ENDED
    conversation.save(update_fields=["status", "updated_at"])
