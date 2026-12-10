from datetime import datetime

import httpx

from app.core.config import settings

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"


async def ask_gemini(prompt: str) -> tuple[bool, str]:
    """Query Gemini API for general voice/text questions when no local intent matches."""
    if not settings.gemini_api_key:
        return False, "Gemini API key not configured (set NOVA_GEMINI_API_KEY)"

    now_str = datetime.now().strftime("%A, %B %d, %Y, %I:%M %p")
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": f"Current local date and time: {now_str}. Answer concisely in 1-2 sentences for a voice assistant: {prompt}"
                    }
                ]
            }
        ]
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                GEMINI_URL,
                headers={"x-goog-api-key": settings.gemini_api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return True, text
    except Exception as exc:
        return False, f"Gemini error: {exc}"

