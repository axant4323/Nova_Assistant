import shutil
import subprocess
from typing import Any

# Explicit allowlist of launchable desktop applications (never execute arbitrary shell strings)
ALLOWED_APPS: dict[str, list[str]] = {
    "intellij": ["idea"],
    "idea": ["idea"],
    "code": ["code"],
    "vscode": ["code"],
    "firefox": ["firefox"],
    "chrome": ["google-chrome"],
    "terminal": ["gnome-terminal"],
    "files": ["nautilus"],
    "antigravity": ["antigravity"],
    "youtube music": ["gtk-launch", "brave-cinhimbnkkaeohfgghhklpknlkffjgod-Default.desktop"],
    "music": ["gtk-launch", "brave-cinhimbnkkaeohfgghhklpknlkffjgod-Default.desktop"],
    "youtube": ["gtk-launch", "brave-agimnkijcaahngcdmfeangaknmldooml-Default.desktop"],
    "system monitor": ["gnome-system-monitor"],
    "task manager": ["gnome-system-monitor"],
    "whatsapp": ["gtk-launch", "brave-hnpfjngllnobngcgfapefoaidbinmjnm-Default.desktop"],
    "github": ["xdg-open", "https://github.com"],
    "netflix": ["xdg-open", "https://www.netflix.com"],
    "prime video": ["xdg-open", "https://www.primevideo.com"],
    "primevideo": ["xdg-open", "https://www.primevideo.com"],
    "settings": ["gnome-control-center"],
}


class LaptopExecutor:
    """Safe, allowlisted command executor for the Ubuntu host."""

    def __init__(self, dry_run: bool = True) -> None:
        self.dry_run = dry_run

    def execute(self, intent: str, parameters: dict[str, Any]) -> tuple[bool, str]:
        if intent == "laptop.open_application":
            app_key = str(parameters.get("app", "")).strip().lower()
            cmd = ALLOWED_APPS.get(app_key)
            if cmd is None:
                return False, f"Application '{app_key}' is not in the allowlist"
            if self.dry_run:
                return True, f"[dry-run] Would launch {app_key} ({cmd[0]})"
            if shutil.which("wmctrl") is not None:
                res = subprocess.run(["wmctrl", "-a", app_key], capture_output=True)
                if res.returncode == 0:
                    return True, f"Switched to open {app_key} window"
            if shutil.which(cmd[0]) is None:
                return False, f"Executable '{cmd[0]}' not found on PATH"
            subprocess.Popen(cmd, start_new_session=True)
            return True, f"Launched {app_key}"

        if intent == "laptop.lock":
            if self.dry_run:
                return True, "[dry-run] Would lock Ubuntu session"
            subprocess.run(["loginctl", "lock-session"], check=True)
            return True, "Ubuntu session locked"

        if intent == "laptop.shutdown":
            if self.dry_run:
                return True, "[dry-run] Would shut down Ubuntu"
            subprocess.run(["systemctl", "poweroff"], check=True)
            return True, "Shutting down Ubuntu"

        if intent == "device.status":
            return True, "Ubuntu Core is online"

        if intent.startswith("media."):
            media_cmds = {
                "media.play": ["playerctl", "play-pause"],
                "media.pause": ["playerctl", "play-pause"],
                "media.resume": ["playerctl", "play"],
                "media.stop": ["playerctl", "stop"],
                "media.next": ["playerctl", "next"],
                "media.previous": ["playerctl", "previous"],
                "media.volume_up": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "+5%"],
                "media.volume_down": ["pactl", "set-sink-volume", "@DEFAULT_SINK@", "-5%"],
            }
            cmd = media_cmds.get(intent)
            if cmd:
                if self.dry_run:
                    return True, f"[dry-run] Would run {cmd[0]}"
                subprocess.run(cmd, check=False)
                return True, f"Executed {intent} on Ubuntu"

        return False, f"Unsupported laptop intent: {intent}"

