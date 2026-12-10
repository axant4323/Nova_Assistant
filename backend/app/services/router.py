from typing import Any

from app.database.db import Database
from app.models.schemas import CommandRequest, CommandResponse, CommandStatus, DeviceStatus
from app.core.config import settings
from app.integrations.gemini_client import ask_gemini
from app.integrations.lg_tv import execute_tv_intent
from app.services.intent_parser import ALLOWLISTED_INTENTS, parse_text_to_intent
from app.services.laptop_executor import LaptopExecutor
from app.services.mqtt_client import MQTTService
from app.services.routines import run_routine


class CommandRouter:
    """Validates, resolves, and routes commands to target devices."""

    def __init__(self, db: Database, mqtt: MQTTService, simulator_mode: bool = True) -> None:
        self.db = db
        self.mqtt = mqtt
        self.simulator_mode = simulator_mode
        self.laptop = LaptopExecutor(dry_run=simulator_mode)

    async def handle_command(self, cmd: CommandRequest) -> CommandResponse:
        # 1. Duplicate command check
        existing = await self.db.get_command(cmd.command_id)
        if existing is not None:
            return CommandResponse(
                command_id=cmd.command_id,
                status=CommandStatus(existing["status"]),
                message=f"Duplicate command ignored: {existing['message']}",
                intent=existing["intent"],
                target_device=existing["target_device"],
            )

        # 2. Intent resolution
        intent = cmd.intent
        params: dict[str, Any] = dict(cmd.parameters)
        if not intent and cmd.raw_text:
            parsed_intent, parsed_params = parse_text_to_intent(cmd.raw_text)
            intent = parsed_intent
            params = {**parsed_params, **params}

        if not intent and cmd.raw_text and settings.gemini_api_key:
            ok, reply = await ask_gemini(cmd.raw_text)
            g_status = CommandStatus.SUCCESS if ok else CommandStatus.FAILED
            await self.db.save_command(
                cmd.command_id, cmd.source_device, "ai.gemini", "ubuntu_core", params,
                g_status.value, reply, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=g_status,
                message=reply,
                intent="ai.gemini",
                target_device="ubuntu_core",
            )

        if not intent or intent not in ALLOWLISTED_INTENTS:
            msg = f"Intent '{intent}' is not allowlisted or could not be parsed"
            await self.db.save_command(
                cmd.command_id, cmd.source_device, intent, cmd.target_device, params,
                CommandStatus.REJECTED.value, msg, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=CommandStatus.REJECTED,
                message=msg,
                intent=intent,
                target_device=cmd.target_device,
            )

        spec = ALLOWLISTED_INTENTS[intent]
        target = cmd.target_device or spec["default_target"]

        # 3. Sensitive action confirmation
        if spec["requires_confirmation"] and not cmd.confirmed:
            msg = f"Confirmation required for sensitive intent '{intent}'"
            await self.db.save_command(
                cmd.command_id, cmd.source_device, intent, target, params,
                CommandStatus.CONFIRMATION_REQUIRED.value, msg, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=CommandStatus.CONFIRMATION_REQUIRED,
                message=msg,
                intent=intent,
                target_device=target,
                requires_confirmation=True,
            )

        # 4. Target device availability check
        device = await self.db.get_device(target)
        if device is None and not self.simulator_mode:
            msg = f"Target device '{target}' is not registered"
            await self.db.save_command(
                cmd.command_id, cmd.source_device, intent, target, params,
                CommandStatus.FAILED.value, msg, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=CommandStatus.FAILED,
                message=msg,
                intent=intent,
                target_device=target,
            )

        if device is not None and device["status"] == DeviceStatus.OFFLINE.value:
            msg = f"Target device '{target}' is offline"
            await self.db.save_command(
                cmd.command_id, cmd.source_device, intent, target, params,
                CommandStatus.FAILED.value, msg, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=CommandStatus.FAILED,
                message=msg,
                intent=intent,
                target_device=target,
            )

        # 5. Routine execution
        if intent.startswith("routine."):
            r_status, r_msg, r_steps = await run_routine(self, cmd, intent)
            await self.db.save_command(
                cmd.command_id, cmd.source_device, intent, target, params,
                r_status.value, r_msg, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=r_status,
                message=r_msg,
                intent=intent,
                target_device=target,
                data={"steps": r_steps},
            )

        # 6. Local Ubuntu execution or LG TV or MQTT routing
        if intent.startswith("tv."):
            ok, tv_msg = await execute_tv_intent(intent, dry_run=self.simulator_mode)
            final_status = CommandStatus.SUCCESS if ok else CommandStatus.FAILED
            await self.db.save_command(
                cmd.command_id, cmd.source_device, intent, target, params,
                final_status.value, tv_msg, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=final_status,
                message=tv_msg,
                intent=intent,
                target_device=target,
            )

        if target == "ubuntu_core" and (intent.startswith("laptop.") or intent.startswith("media.") or intent == "device.status"):
            ok, exec_msg = self.laptop.execute(intent, params)
            final_status = CommandStatus.SUCCESS if ok else CommandStatus.FAILED
            await self.db.save_command(
                cmd.command_id, cmd.source_device, intent, target, params,
                final_status.value, exec_msg, cmd.created_at,
            )
            return CommandResponse(
                command_id=cmd.command_id,
                status=final_status,
                message=exec_msg,
                intent=intent,
                target_device=target,
                data={"parameters": params},
            )

        topic = f"nova/devices/{target}/command"
        self.mqtt.publish(
            topic,
            {
                "command_id": cmd.command_id,
                "source_device": cmd.source_device,
                "intent": intent,
                "target_device": target,
                "parameters": params,
                "created_at": cmd.created_at,
            },
        )

        final_status = CommandStatus.SUCCESS if self.simulator_mode else CommandStatus.ROUTED
        msg = f"Executed {intent} on {target}" if self.simulator_mode else f"Routed {intent} to {target}"
        await self.db.save_command(
            cmd.command_id, cmd.source_device, intent, target, params,
            final_status.value, msg, cmd.created_at,
        )
        return CommandResponse(
            command_id=cmd.command_id,
            status=final_status,
            message=msg,
            intent=intent,
            target_device=target,
            data={"parameters": params},
        )

