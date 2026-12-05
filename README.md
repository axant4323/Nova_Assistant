# PROJECT NOVA — Personal Multi-Device Voice Assistant

**NOVA** is a local-first, multi-device, multi-room personal voice assistant designed to run over your local Wi-Fi network without mandatory cloud dependencies.

## Implemented Components

### 1. NOVA Core Backend (`backend/`)
- **FastAPI + WebSockets**: REST API (`/health`, `/ready`, `/devices/register`, `/devices`, `/commands`, `/commands/history`, `/notifications`) and live `/ws/dashboard` stream.
- **SQLite Persistence**: Async `aiosqlite` storage for registered devices, command history, and forwarded phone notifications.
- **Security**: Per-device SHA-256 hashed bearer tokens, sliding-window rate limiting, and an allowlisted intent/application registry.
- **Ubuntu Laptop Executor**: Allowlisted app launcher (`intellij`, `code`, `firefox`, `chrome`, `terminal`, `files`), `laptop.lock` (`loginctl lock-session`), and confirmation-gated `laptop.shutdown` (`systemctl poweroff`).
- **Automation Routines**: `routine.good_night` and `routine.good_morning` with per-step failure isolation.
- **MQTT**: `paho-mqtt` integration (`nova/devices/{id}/command`) with in-memory fallback.

### 2. NOVA Dashboard PWA (`dashboard/`)
- Dark command-centre React + TypeScript UI with live WebSocket updates, natural-language command bar, media controls, routines, and command history.

### 3. NOVA Hub Android App (`android/nova-hub/`)
- **Landscape Desk Console** for Redmi 8A Dual (Android 10, 3 GB RAM):
  - **HOME**: 12-hour digital clock, pulsing voice orb, natural-language command bar, mini Bluetooth player, and live status log.
  - **MEDIA**: Bluetooth speaker transport & volume controls + `MediaSessionManager` active track metadata.
  - **PC/AUTO**: Good Morning, Good Night, Lock PC, and Shutdown PC (with Antigravity Accept/Deny confirmation banner).
  - **ALERTS**: Pixel 10a notification feed.
  - **SETUP**: Configurable Core URL and reconnect controls.
- **Offline Wake Word**: `WakeWordService` using `vosk-android` (`"hey nova"`) with automatic microphone handoff to `RecognizerIntent` and audio-focus ducking.

---

## Quick Start

### 1. Backend (Ubuntu)
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
NOVA_SIMULATOR_MODE=false uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Run tests:
```bash
cd backend
.venv/bin/pytest -v
```

### 2. Dashboard (Web)
```bash
cd dashboard
npm install
npm run dev
```

### 3. Redmi 8A Dual Hub (Android)
```bash
adb reverse tcp:8000 tcp:8000
cd android/nova-hub
gradle assembleDebug
adb install -r app/build/outputs/apk/debug/app-debug.apk
```
