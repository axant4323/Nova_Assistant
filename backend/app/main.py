from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import settings
from app.database.db import Database
from app.security.auth import RateLimiter
from app.services.mqtt_client import MQTTService
from app.services.router import CommandRouter


def create_app(db_path: str | None = None, simulator_mode: bool | None = None) -> FastAPI:
    resolved_db = db_path or settings.db_path
    resolved_sim = settings.simulator_mode if simulator_mode is None else simulator_mode

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(resolved_db)
        await db.connect()
        mqtt = MQTTService(settings.mqtt_host, settings.mqtt_port, settings.mqtt_enabled)
        mqtt.connect()

        ws_clients: set[WebSocket] = set()

        async def ws_broadcast(message: dict[str, Any]) -> None:
            dead: list[WebSocket] = []
            for client in ws_clients:
                try:
                    await client.send_json(message)
                except Exception:
                    dead.append(client)
            for client in dead:
                ws_clients.discard(client)

        app.state.db = db
        app.state.mqtt = mqtt
        app.state.router = CommandRouter(db=db, mqtt=mqtt, simulator_mode=resolved_sim)
        app.state.rate_limiter = RateLimiter(settings.rate_limit_per_minute)
        app.state.ws_clients = ws_clients
        app.state.ws_broadcast = ws_broadcast

        try:
            yield
        finally:
            mqtt.disconnect()
            await db.close()

    app = FastAPI(title="NOVA Core", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()

