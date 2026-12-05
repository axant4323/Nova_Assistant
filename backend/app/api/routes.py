from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect, status

from app.models.schemas import (
    ApprovalRequest,
    ApprovalRespond,
    CommandRequest,
    CommandResponse,
    DeviceInfo,
    DeviceRegisterRequest,
    DeviceRegisterResponse,
    DeviceStatus,
    PhoneNotification,
)
from app.security.auth import (
    generate_device_token,
    hash_token,
    require_device_or_admin_auth,
)

router = APIRouter()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "nova-core"}


@router.get("/ready")
async def ready(request: Request) -> dict[str, str]:
    if getattr(request.app.state, "db", None) is None:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="DB not ready")
    return {"status": "ready"}


@router.post("/devices/register", response_model=DeviceRegisterResponse)
async def register_device(
    payload: DeviceRegisterRequest,
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> DeviceRegisterResponse:
    request.app.state.rate_limiter.check(caller)
    raw_token = generate_device_token()
    record = await request.app.state.db.upsert_device(
        device_id=payload.device_id,
        name=payload.name,
        device_type=payload.device_type.value,
        capabilities=payload.capabilities,
        token_hash=hash_token(raw_token),
        status=DeviceStatus.ONLINE.value,
    )
    return DeviceRegisterResponse(
        device=DeviceInfo(**{k: v for k, v in record.items() if k != "token_hash"}),
        token=raw_token,
    )


@router.get("/devices", response_model=list[DeviceInfo])
async def list_devices(
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> list[DeviceInfo]:
    request.app.state.rate_limiter.check(caller)
    rows = await request.app.state.db.list_devices()
    return [DeviceInfo(**r) for r in rows]


@router.post("/devices/{device_id}/status")
async def update_status(
    device_id: str,
    new_status: DeviceStatus,
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> dict[str, str]:
    request.app.state.rate_limiter.check(caller)
    existing = await request.app.state.db.get_device(device_id)
    if existing is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Device not found")
    await request.app.state.db.update_device_status(device_id, new_status.value)
    return {"device_id": device_id, "status": new_status.value}


@router.post("/commands", response_model=CommandResponse)
async def submit_command(
    payload: CommandRequest,
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> CommandResponse:
    request.app.state.rate_limiter.check(caller)
    resp = await request.app.state.router.handle_command(payload)
    await request.app.state.ws_broadcast({"type": "command_update", "payload": resp.model_dump()})
    return resp


@router.get("/commands/history")
async def command_history(
    request: Request,
    limit: int = 50,
    caller: str = Depends(require_device_or_admin_auth),
) -> list[dict]:
    request.app.state.rate_limiter.check(caller)
    return await request.app.state.db.list_commands(limit=limit)


@router.post("/notifications")
async def push_notification(
    payload: PhoneNotification,
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> dict[str, str]:
    request.app.state.rate_limiter.check(caller)
    await request.app.state.db.save_notification(
        payload.notification_id,
        payload.source_device,
        payload.app_name,
        payload.title,
        payload.body,
        payload.created_at,
    )
    await request.app.state.ws_broadcast({"type": "phone_notification", "payload": payload.model_dump()})
    return {"status": "ok", "notification_id": payload.notification_id}


@router.get("/notifications")
async def list_notifications(
    request: Request,
    limit: int = 25,
    caller: str = Depends(require_device_or_admin_auth),
) -> list[dict]:
    request.app.state.rate_limiter.check(caller)
    return await request.app.state.db.list_notifications(limit=limit)


@router.post("/approvals/request")
async def request_approval(
    payload: ApprovalRequest,
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> dict[str, str]:
    request.app.state.rate_limiter.check(caller)
    approvals = getattr(request.app.state, "approvals", {})
    approvals[payload.approval_id] = "pending"
    request.app.state.approvals = approvals
    await request.app.state.ws_broadcast({"type": "antigravity_approval", "payload": payload.model_dump()})
    return {"approval_id": payload.approval_id, "status": "pending"}


@router.post("/approvals/{approval_id}/respond")
async def respond_approval(
    approval_id: str,
    payload: ApprovalRespond,
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> dict[str, str]:
    request.app.state.rate_limiter.check(caller)
    approvals = getattr(request.app.state, "approvals", {})
    status_str = "approved" if payload.approved else "denied"
    approvals[approval_id] = status_str
    request.app.state.approvals = approvals
    await request.app.state.ws_broadcast({"type": "antigravity_approval_resolved", "payload": {"approval_id": approval_id, "status": status_str}})
    return {"approval_id": approval_id, "status": status_str}


@router.get("/approvals/{approval_id}")
async def get_approval_status(
    approval_id: str,
    request: Request,
    caller: str = Depends(require_device_or_admin_auth),
) -> dict[str, str]:
    approvals = getattr(request.app.state, "approvals", {})
    return {"approval_id": approval_id, "status": approvals.get(approval_id, "unknown")}


@router.websocket("/ws/dashboard")
async def dashboard_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    clients: set[WebSocket] = websocket.app.state.ws_clients
    clients.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        clients.discard(websocket)

