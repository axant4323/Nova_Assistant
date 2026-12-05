from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class DeviceStatus(str, Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    CONNECTING = "connecting"
    UNAVAILABLE = "unavailable"


class DeviceType(str, Enum):
    HUB = "hub"
    SATELLITE = "satellite"
    SERVER = "server"
    REMOTE = "remote"
    TV = "tv"
    SPEAKER = "speaker"


class CommandStatus(str, Enum):
    PENDING = "pending"
    ROUTED = "routed"
    SUCCESS = "success"
    FAILED = "failed"
    CONFIRMATION_REQUIRED = "confirmation_required"
    REJECTED = "rejected"


class DeviceRegisterRequest(BaseModel):
    device_id: str = Field(..., min_length=2, max_length=64, pattern=r"^[a-z0-9_-]+$")
    name: str = Field(..., min_length=1, max_length=100)
    device_type: DeviceType
    capabilities: list[str] = Field(default_factory=list)


class DeviceInfo(BaseModel):
    device_id: str
    name: str
    device_type: DeviceType
    status: DeviceStatus = DeviceStatus.OFFLINE
    capabilities: list[str] = Field(default_factory=list)
    last_seen: str | None = None


class DeviceRegisterResponse(BaseModel):
    device: DeviceInfo
    token: str


class CommandRequest(BaseModel):
    command_id: str = Field(default_factory=lambda: str(uuid4()))
    source_device: str = Field(..., min_length=2, max_length=64)
    intent: str | None = None
    raw_text: str | None = None
    target_device: str | None = None
    parameters: dict[str, Any] = Field(default_factory=dict)
    confirmed: bool = False
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class CommandResponse(BaseModel):
    command_id: str
    status: CommandStatus
    message: str
    intent: str | None = None
    target_device: str | None = None
    requires_confirmation: bool = False
    data: dict[str, Any] = Field(default_factory=dict)


class PhoneNotification(BaseModel):
    notification_id: str = Field(default_factory=lambda: str(uuid4()))
    source_device: str = "pixel_10a"
    app_name: str
    title: str
    body: str = ""
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


class ApprovalRequest(BaseModel):
    approval_id: str = Field(default_factory=lambda: str(uuid4()))
    title: str
    description: str = ""
    action_type: str = "review"


class ApprovalRespond(BaseModel):
    approved: bool

