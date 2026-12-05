import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path):
    db_file = str(tmp_path / "test_nova.db")
    app = create_app(db_path=db_file, simulator_mode=True)
    with TestClient(app) as c:
        yield c


def auth_headers(token: str | None = None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token or settings.admin_bootstrap_token}"}


def test_health_and_ready(client: TestClient):
    r1 = client.get("/health")
    assert r1.status_code == 200
    assert r1.json()["status"] == "ok"

    r2 = client.get("/ready")
    assert r2.status_code == 200
    assert r2.json()["status"] == "ready"


def test_auth_required(client: TestClient):
    r = client.get("/devices")
    assert r.status_code == 401

    r_bad = client.get("/devices", headers=auth_headers("wrong-token"))
    assert r_bad.status_code == 401


def test_device_registration_and_token_auth(client: TestClient):
    reg = client.post(
        "/devices/register",
        headers=auth_headers(),
        json={
            "device_id": "redmi_hub",
            "name": "Redmi 8A Dual",
            "device_type": "hub",
            "capabilities": ["media.play", "tts"],
        },
    )
    assert reg.status_code == 200
    data = reg.json()
    assert data["device"]["device_id"] == "redmi_hub"
    device_token = data["token"]

    # Device can authenticate using its own issued token
    devices = client.get("/devices", headers=auth_headers(device_token))
    assert devices.status_code == 200
    assert len(devices.json()) == 1


def test_intent_parsing_and_mqtt_routing(client: TestClient):
    resp = client.post(
        "/commands",
        headers=auth_headers(),
        json={
            "source_device": "redmi_hub",
            "raw_text": "Hey Nova, play lofi music",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "success"
    assert body["intent"] == "media.play"
    assert body["target_device"] == "redmi_hub"

    published = client.app.state.mqtt.published_messages
    assert len(published) == 1
    topic, payload = published[0]
    assert topic == "nova/devices/redmi_hub/command"
    assert payload["parameters"]["query"] == "lofi music"


def test_reject_unlisted_intent(client: TestClient):
    resp = client.post(
        "/commands",
        headers=auth_headers(),
        json={
            "source_device": "redmi_hub",
            "intent": "shell.exec_arbitrary",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "rejected"


def test_sensitive_action_requires_confirmation(client: TestClient):
    resp1 = client.post(
        "/commands",
        headers=auth_headers(),
        json={
            "command_id": "cmd-shutdown-1",
            "source_device": "redmi_hub",
            "intent": "laptop.shutdown",
            "confirmed": False,
        },
    )
    assert resp1.status_code == 200
    assert resp1.json()["status"] == "confirmation_required"
    assert resp1.json()["requires_confirmation"] is True

    resp2 = client.post(
        "/commands",
        headers=auth_headers(),
        json={
            "command_id": "cmd-shutdown-2",
            "source_device": "redmi_hub",
            "intent": "laptop.shutdown",
            "confirmed": True,
        },
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "success"


def test_offline_device_handling(client: TestClient):
    client.post(
        "/devices/register",
        headers=auth_headers(),
        json={
            "device_id": "redmi_hub",
            "name": "Redmi 8A Dual",
            "device_type": "hub",
        },
    )
    client.post(
        "/devices/redmi_hub/status?new_status=offline",
        headers=auth_headers(),
    )

    resp = client.post(
        "/commands",
        headers=auth_headers(),
        json={
            "source_device": "ubuntu_core",
            "intent": "media.play",
            "target_device": "redmi_hub",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "failed"
    assert "offline" in resp.json()["message"]


def test_duplicate_command_ignored(client: TestClient):
    payload = {
        "command_id": "dup-123",
        "source_device": "redmi_hub",
        "intent": "media.pause",
    }
    r1 = client.post("/commands", headers=auth_headers(), json=payload)
    assert r1.json()["status"] == "success"

    r2 = client.post("/commands", headers=auth_headers(), json=payload)
    assert "Duplicate command ignored" in r2.json()["message"]

