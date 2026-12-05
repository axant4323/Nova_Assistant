# NOVA Security Model

1. **Local-First**: Designed for local Wi-Fi operation; no public internet exposure by default.
2. **Device Authentication**: Every device registers and receives a unique cryptographic bearer token (`secrets.token_urlsafe(32)`), stored hashed (SHA-256) in SQLite.
3. **Allowlisted Actions**: Commands are validated against an explicit intent & application allowlist. Arbitrary shell execution from speech or user input is strictly forbidden.
4. **Sensitive Action Confirmation**: Destructive/sensitive intents (`laptop.shutdown`, `laptop.lock`, etc.) require explicit confirmation (`confirmed: true`) before execution.
5. **Rate Limiting**: Per-client/per-device sliding window rate limiting on API endpoints.
6. **Privacy**: Raw audio is not persisted by default.

