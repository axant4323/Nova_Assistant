from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def auth_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.admin_bootstrap_token}"}


def test_good_night_routine(tmp_path):
    app = create_app(db_path=str(tmp_path / "routines.db"), simulator_mode=True)
    with TestClient(app) as client:
        resp = client.post(
            "/commands",
            headers=auth_headers(),
            json={
                "source_device": "redmi_hub",
                "raw_text": "Hey Nova, good night",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "success"
        assert body["intent"] == "routine.good_night"
        assert len(body["data"]["steps"]) == 3


def test_good_morning_routine_with_offline_device(tmp_path):
    app = create_app(db_path=str(tmp_path / "routines_offline.db"), simulator_mode=True)
    with TestClient(app) as client:
        client.post(
            "/devices/register",
            headers=auth_headers(),
            json={"device_id": "redmi_hub", "name": "Redmi 8A Dual", "device_type": "hub"},
        )
        client.post("/devices/redmi_hub/status?new_status=offline", headers=auth_headers())

        resp = client.post(
            "/commands",
            headers=auth_headers(),
            json={"source_device": "ubuntu_core", "intent": "routine.good_morning"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "success"
        assert "1 step(s) skipped/failed" in body["message"]

