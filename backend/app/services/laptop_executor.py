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

        return False, f"Unsupported laptop intent: {intent}"

