# NOVA Architecture

## Command Pipeline
```
Voice / Text Input
  -> Wake Word Detection (voice only)
  -> Speech Recognition (Vosk / pluggable STT)
  -> Intent Extraction & Entity Resolution
  -> Permission & Safety Validation (Allowlist + Confirmation)
  -> Command Routing (REST / MQTT / Local Executor)
  -> Execution & Acknowledgement
  -> SQLite History + WebSocket Dashboard Update
```

## MQTT Topics
- `nova/devices/{device_id}/command` — Core -> Device commands
- `nova/devices/{device_id}/ack` — Device -> Core execution acknowledgements
- `nova/devices/{device_id}/status` — Device -> Core online/offline/heartbeat
- `nova/broadcast/events` — Core -> All/Dashboard live events

