"""Avatar provider interface.

No avatar vendor is integrated in this build. `AVATAR_PROVIDER=none` is the only working value, and the API reports
`integrated: false` so the UI says so. Add a provider by implementing AvatarProvider and registering it in
get_avatar_provider(); do not report `integrated: true` until it has been tested end to end."""
from django.conf import settings


class AvatarProvider:
    name = "none"
    integrated = False

    def create_session(self, *, persona: str) -> dict:
        raise NotImplementedError


class NoAvatar(AvatarProvider):
    def create_session(self, *, persona):
        raise NotImplementedError("No avatar provider is integrated.")


def get_avatar_provider() -> AvatarProvider:
    return NoAvatar()  # every configured value maps here until a real provider is implemented


def avatar_status():
    configured = settings.AVATAR_PROVIDER
    note = ("No avatar provider is integrated in this build. Interviews use a text and voice interface."
            if configured == "none" else
            f"AVATAR_PROVIDER='{configured}' is set, but no such provider is integrated. Interviews use a text and "
            "voice interface.")
    return {"provider": configured, "integrated": False, "message": note}
