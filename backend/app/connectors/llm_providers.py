from __future__ import annotations

import os
from typing import Optional

import httpx

from app.config import get_settings


def try_live_llm(prompt: str, system_prompt: str, model_name: str) -> Optional[str]:
    """Optional live provider hook. Returns None when no provider key is configured."""
    settings = get_settings()
    lower = model_name.lower()

    try:
        if "gemini" in lower and settings.gemini_api_key:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.0-flash:generateContent?key={settings.gemini_api_key}"
            )
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": prompt}]}],
            }
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data["candidates"][0]["content"]["parts"][0]["text"]

        if ("gpt" in lower or "openai" in lower) and settings.openai_api_key:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                    json={
                        "model": "gpt-4o-mini",
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.0,
                    },
                )
                resp.raise_for_status()
                return resp.json()["choices"][0]["message"]["content"]

        if ("ollama" in lower or "llama" in lower) and settings.ollama_base_url:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(
                    f"{settings.ollama_base_url.rstrip('/')}/api/generate",
                    json={"model": os.getenv("OLLAMA_MODEL", "llama3.1"), "prompt": f"{system_prompt}\n\n{prompt}", "stream": False},
                )
                resp.raise_for_status()
                return resp.json().get("response")
    except Exception:
        return None
    return None
