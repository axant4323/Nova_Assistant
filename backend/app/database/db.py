import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import aiosqlite


class Database:
    """Async SQLite persistence for NOVA devices and command history."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.db_path)
        self._conn.row_factory = aiosqlite.Row
        await self._init_schema()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    async def _init_schema(self) -> None:
        assert self._conn is not None
        await self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                device_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'offline',
                capabilities TEXT NOT NULL DEFAULT '[]',
                token_hash TEXT NOT NULL,
                last_seen TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS commands (
                command_id TEXT PRIMARY KEY,
                source_device TEXT NOT NULL,
                intent TEXT,
                target_device TEXT,
                parameters TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notifications (
                notification_id TEXT PRIMARY KEY,
                source_device TEXT NOT NULL,
                app_name TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        await self._conn.commit()

    async def upsert_device(
        self,
        device_id: str,
        name: str,
        device_type: str,
        capabilities: list[str],
        token_hash: str,
        status: str = "online",
    ) -> dict[str, Any]:
        assert self._conn is not None
        now = datetime.now(timezone.utc).isoformat()
        await self._conn.execute(
            """
            INSERT INTO devices (device_id, name, device_type, status, capabilities, token_hash, last_seen, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO UPDATE SET
                name = excluded.name,
                device_type = excluded.device_type,
                status = excluded.status,
                capabilities = excluded.capabilities,
                token_hash = excluded.token_hash,
                last_seen = excluded.last_seen
            """,
            (device_id, name, device_type, status, json.dumps(capabilities), token_hash, now, now),
        )
        await self._conn.commit()
        return await self.get_device(device_id)  # type: ignore[return-value]

    async def get_device(self, device_id: str) -> dict[str, Any] | None:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT device_id, name, device_type, status, capabilities, token_hash, last_seen FROM devices WHERE device_id = ?",
            (device_id,),
        ) as cursor:
            row = await cursor.fetchone()
            if row is None:
                return None
            return {
                "device_id": row["device_id"],
                "name": row["name"],
                "device_type": row["device_type"],
                "status": row["status"],
                "capabilities": json.loads(row["capabilities"]),
                "token_hash": row["token_hash"],
                "last_seen": row["last_seen"],
            }

    async def list_devices(self) -> list[dict[str, Any]]:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT device_id, name, device_type, status, capabilities, last_seen FROM devices ORDER BY device_id"
        ) as cursor:
            rows = await cursor.fetchall()
            return [
                {
                    "device_id": r["device_id"],
                    "name": r["name"],
                    "device_type": r["device_type"],
                    "status": r["status"],
                    "capabilities": json.loads(r["capabilities"]),
                    "last_seen": r["last_seen"],
                }
                for r in rows
            ]

    async def update_device_status(self, device_id: str, status: str) -> None:
        assert self._conn is not None
        now = datetime.now(timezone.utc).isoformat()
        await self._conn.execute(
            "UPDATE devices SET status = ?, last_seen = ? WHERE device_id = ?",
            (status, now, device_id),
        )
        await self._conn.commit()

    async def get_command(self, command_id: str) -> dict[str, Any] | None:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT * FROM commands WHERE command_id = ?", (command_id,)
        ) as cursor:
            row = await cursor.fetchone()
            if row is None:
                return None
            return dict(row)

    async def save_command(
        self,
        command_id: str,
        source_device: str,
        intent: str | None,
        target_device: str | None,
        parameters: dict[str, Any],
        status: str,
        message: str,
        created_at: str,
    ) -> None:
        assert self._conn is not None
        await self._conn.execute(
            """
            INSERT INTO commands (command_id, source_device, intent, target_device, parameters, status, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(command_id) DO UPDATE SET
                status = excluded.status,
                message = excluded.message
            """,
            (
                command_id,
                source_device,
                intent,
                target_device,
                json.dumps(parameters),
                status,
                message,
                created_at,
            ),
        )
        await self._conn.commit()

    async def list_commands(self, limit: int = 50) -> list[dict[str, Any]]:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT * FROM commands ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
            result = []
            for r in rows:
                item = dict(r)
                item["parameters"] = json.loads(item["parameters"])
                result.append(item)
            return result

    async def save_notification(
        self,
        notification_id: str,
        source_device: str,
        app_name: str,
        title: str,
        body: str,
        created_at: str,
    ) -> None:
        assert self._conn is not None
        await self._conn.execute(
            """
            INSERT OR REPLACE INTO notifications (notification_id, source_device, app_name, title, body, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (notification_id, source_device, app_name, title, body, created_at),
        )
        await self._conn.commit()

    async def list_notifications(self, limit: int = 25) -> list[dict[str, Any]]:
        assert self._conn is not None
        async with self._conn.execute(
            "SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?", (limit,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(r) for r in rows]

