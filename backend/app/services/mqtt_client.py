import json
from typing import Any

import paho.mqtt.client as mqtt


class MQTTService:
    """Wrapper around paho-mqtt with safe in-memory fallback when disabled."""

    def __init__(self, host: str, port: int, enabled: bool = False) -> None:
        self.host = host
        self.port = port
        self.enabled = enabled
        self.published_messages: list[tuple[str, dict[str, Any]]] = []
        self._client: mqtt.Client | None = None

    def connect(self) -> None:
        if not self.enabled:
            return
        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nova-core")
        self._client.connect(self.host, self.port, keepalive=60)
        self._client.loop_start()

    def disconnect(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None

    def publish(self, topic: str, payload: dict[str, Any]) -> None:
        self.published_messages.append((topic, payload))
        if self.enabled and self._client is not None:
            self._client.publish(topic, json.dumps(payload), qos=1)

