#!/usr/bin/env python3
"""Mirrors Ubuntu desktop notifications (D-Bus) to NOVA Core -> Redmi Hub."""

import json
import re
import subprocess
import urllib.request

NOVA_URL = "http://localhost:8000/notifications"
TOKEN = "nova-dev-bootstrap-token"


def send_to_nova(app_name: str, title: str, body: str) -> None:
    payload = json.dumps(
        {
            "source_device": "ubuntu_core",
            "app_name": app_name or "Ubuntu",
            "title": title or "Notification",
            "body": body or "",
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        NOVA_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {TOKEN}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3):
            pass
    except Exception:
        pass


def main() -> None:
    proc = subprocess.Popen(
        [
            "dbus-monitor",
            "--session",
            "interface='org.freedesktop.Notifications',member='Notify'",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    assert proc.stdout is not None
    strings: list[str] = []
    in_notify = False
    for line in proc.stdout:
        line = line.strip()
        if "member=Notify" in line:
            in_notify = True
            strings = []
            continue
        if in_notify:
            m = re.match(r'^string "(.*)"$', line)
            if m:
                strings.append(m.group(1))
            if len(strings) >= 5:
                app_name, _, _, summary, body = strings[:5]
                if summary or body:
                    send_to_nova(app_name, summary, body)
                in_notify = False


if __name__ == "__main__":
    main()

