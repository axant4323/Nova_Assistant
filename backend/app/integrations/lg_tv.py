import socket
from pathlib import Path

from aiowebostv import WebOsClient

TV_IP = "192.168.29.44"
TV_MAC = "18:58:80:9a:6a:7e"
KEY_FILE = Path(__file__).resolve().parents[2] / ".tv_client_key"


def _send_wol(mac: str) -> None:
    mac_bytes = bytes.fromhex(mac.replace(":", "").replace("-", ""))
    packet = b"\xff" * 6 + mac_bytes * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(packet, ("255.255.255.255", 9))


async def execute_tv_intent(intent: str, dry_run: bool = False) -> tuple[bool, str]:
    if dry_run:
        return True, f"[dry-run] Would execute {intent} on LG TV ({TV_IP})"

    if intent == "tv.power_on":
        _send_wol(TV_MAC)
        return True, f"Sent Wake-on-LAN to LG TV ({TV_MAC})"

    saved_key = KEY_FILE.read_text().strip() if KEY_FILE.exists() else None
    client = WebOsClient(TV_IP, client_key=saved_key)
    try:
        await client.connect()
        if client.client_key and client.client_key != saved_key:
            KEY_FILE.write_text(client.client_key)

        if intent == "tv.power_off":
            await client.power_off()
            return True, "LG TV powered off"
        if intent == "tv.volume_up":
            await client.volume_up()
            return True, "LG TV volume up"
        if intent == "tv.volume_down":
            await client.volume_down()
            return True, "LG TV volume down"
        if intent == "tv.mute":
            await client.set_mute(True)
            return True, "LG TV muted"
        if intent == "tv.launch_youtube":
            await client.launch_app("youtube.leanback.v4")
            return True, "Launched YouTube on LG TV"
        if intent == "tv.launch_netflix":
            await client.launch_app("netflix")
            return True, "Launched Netflix on LG TV"
        if intent == "tv.launch_prime":
            await client.launch_app("amazon")
            return True, "Launched Prime Video on LG TV"
        if intent in ("tv.hdmi_1", "tv.hdmi_2", "tv.hdmi_3"):
            num = intent.split("_")[1]
            await client.set_input(f"HDMI_{num}")
            return True, f"Switched LG TV to HDMI {num}"
        return False, f"Unsupported TV intent: {intent}"
    except Exception as exc:
        return False, f"LG TV error: {exc}"
    finally:
        await client.disconnect()

