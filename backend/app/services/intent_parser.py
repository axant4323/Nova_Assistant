from typing import Any

# Allowlisted intents mapped to default target device and whether confirmation is required
ALLOWLISTED_INTENTS: dict[str, dict[str, Any]] = {
    "media.play": {"default_target": "redmi_hub", "requires_confirmation": False},
    "media.pause": {"default_target": "redmi_hub", "requires_confirmation": False},
    "media.resume": {"default_target": "redmi_hub", "requires_confirmation": False},
    "media.stop": {"default_target": "redmi_hub", "requires_confirmation": False},
    "media.volume_up": {"default_target": "redmi_hub", "requires_confirmation": False},
    "media.volume_down": {"default_target": "redmi_hub", "requires_confirmation": False},
    "media.next": {"default_target": "redmi_hub", "requires_confirmation": False},
    "media.previous": {"default_target": "redmi_hub", "requires_confirmation": False},
    "tv.power_on": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.power_off": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.volume_up": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.volume_down": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.mute": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.launch_youtube": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.launch_netflix": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.launch_prime": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.hdmi_1": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.hdmi_2": {"default_target": "lg_tv", "requires_confirmation": False},
    "tv.hdmi_3": {"default_target": "lg_tv", "requires_confirmation": False},
    "laptop.open_application": {"default_target": "ubuntu_core", "requires_confirmation": False},
    "laptop.lock": {"default_target": "ubuntu_core", "requires_confirmation": False},
    "laptop.shutdown": {"default_target": "ubuntu_core", "requires_confirmation": True},
    "device.status": {"default_target": "ubuntu_core", "requires_confirmation": False},
    "routine.good_night": {"default_target": "ubuntu_core", "requires_confirmation": False},
    "routine.good_morning": {"default_target": "ubuntu_core", "requires_confirmation": False},
}


def parse_text_to_intent(raw_text: str) -> tuple[str | None, dict[str, Any]]:
    """Deterministic rule-based intent parser for natural voice/text commands."""
    text = raw_text.strip().lower()
    if text.startswith("hey nova"):
        text = text.removeprefix("hey nova").strip(" ,.")

    if not text:
        return None, {}

    if "good night" in text or "goodnight" in text:
        return "routine.good_night", {}
    if "good morning" in text:
        return "routine.good_morning", {}
    if "turn off tv" in text or "tv off" in text:
        return "tv.power_off", {}
    if "turn on tv" in text or "tv on" in text:
        return "tv.power_on", {}
    if "pause" in text:
        return "media.pause", {}
    if "resume" in text:
        return "media.resume", {}
    if "stop music" in text or text == "stop":
        return "media.stop", {}
    if "next track" in text or "next song" in text:
        return "media.next", {}
    if "previous track" in text or "previous song" in text:
        return "media.previous", {}
    if "volume up" in text:
        return "media.volume_up", {}
    if "volume down" in text:
        return "media.volume_down", {}
    if text.startswith("play "):
        query = text.removeprefix("play ").strip()
        return "media.play", {"query": query}
    if "play " in text and "music" in text:
        return "media.play", {"query": text}
    if "lock laptop" in text or "lock computer" in text or "lock pc" in text or "lock the pc" in text:
        return "laptop.lock", {}
    if "shutdown laptop" in text or "shut down laptop" in text or "shutdown pc" in text or "shut down pc" in text or "shutdown the pc" in text:
        return "laptop.shutdown", {}
    if text.startswith("open "):
        app_name = text.removeprefix("open ").strip()
        if app_name in ("music", "youtube music"):
            app_name = "youtube music"
        elif app_name in ("system monitor", "task manager"):
            app_name = "system monitor"
        return "laptop.open_application", {"app": app_name}
    if "status" in text:
        return "device.status", {}

    return None, {}

