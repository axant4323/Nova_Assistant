from typing import Any

from app.models.schemas import CommandRequest, CommandStatus

ROUTINES: dict[str, list[dict[str, Any]]] = {
    "routine.good_night": [
        {"intent": "media.stop", "target_device": "redmi_hub"},
        {"intent": "tv.power_off", "target_device": "lg_tv"},
        {"intent": "laptop.lock", "target_device": "ubuntu_core"},
    ],
    "routine.good_morning": [
        {"intent": "device.status", "target_device": "ubuntu_core"},
        {"intent": "media.play", "target_device": "redmi_hub", "parameters": {"query": "morning chill"}},
    ],
}


async def run_routine(router: Any, cmd: CommandRequest, intent: str) -> tuple[CommandStatus, str, list[dict[str, Any]]]:
    """Execute a multi-step routine, isolating per-step failures."""
    steps = ROUTINES.get(intent)
    if not steps:
        return CommandStatus.FAILED, f"Unknown routine: {intent}", []

    results: list[dict[str, Any]] = []
    failures = 0
    for idx, step in enumerate(steps):
        sub_cmd = CommandRequest(
            command_id=f"{cmd.command_id}-step-{idx}",
            source_device=cmd.source_device,
            intent=step["intent"],
            target_device=step.get("target_device"),
            parameters=step.get("parameters", {}),
            confirmed=cmd.confirmed,
        )
        resp = await router.handle_command(sub_cmd)
        results.append({"intent": step["intent"], "status": resp.status.value, "message": resp.message})
        if resp.status in (CommandStatus.FAILED, CommandStatus.REJECTED):
            failures += 1

    if failures == 0:
        return CommandStatus.SUCCESS, f"Routine {intent} completed ({len(steps)} steps)", results
    return CommandStatus.SUCCESS, f"Routine {intent} completed with {failures} step(s) skipped/failed", results

