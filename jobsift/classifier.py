from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any

from google import genai

from .config import Settings


LOGGER = logging.getLogger(__name__)


JOB_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "relevant": {"type": "boolean"},
        "priority": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW", "IGNORE"]},
        "score": {"type": "integer", "minimum": 0, "maximum": 100},
        "company": {"type": "string"},
        "role": {"type": "string"},
        "experience": {"type": "string"},
        "location": {"type": "string"},
        "apply_link": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": [
        "relevant",
        "priority",
        "score",
        "company",
        "role",
        "experience",
        "location",
        "apply_link",
        "reason",
    ],
}

DEFAULT_CLASSIFICATION: dict[str, Any] = {
    "relevant": False,
    "priority": "IGNORE",
    "score": 0,
    "company": "",
    "role": "",
    "experience": "",
    "location": "",
    "apply_link": "",
    "reason": "Gemini returned malformed or unexpected output.",
}


class JobClassifier:
    def __init__(self, settings: Settings, prompt_path: Path) -> None:
        self.settings = settings
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        self.system_prompt = prompt_path.read_text(encoding="utf-8")

    async def classify(self, message: str) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(1, self.settings.max_retry_attempts + 1):
            try:
                response_text = await asyncio.wait_for(
                    asyncio.to_thread(self._classify_sync, message),
                    timeout=self.settings.request_timeout_seconds,
                )
                parsed = self._parse_response(response_text)
                if parsed is not None:
                    return parsed
                LOGGER.warning("Gemini returned malformed JSON on attempt %s/%s", attempt, self.settings.max_retry_attempts)
            except Exception as exc:
                last_error = exc
                LOGGER.warning(
                    "Gemini classification failed on attempt %s/%s: %s",
                    attempt,
                    self.settings.max_retry_attempts,
                    exc,
                )
                if attempt < self.settings.max_retry_attempts:
                    await asyncio.sleep(self.settings.retry_base_delay_seconds * (2 ** (attempt - 1)))

        LOGGER.error("Gemini classification failed after retries", exc_info=last_error)
        return DEFAULT_CLASSIFICATION.copy()

    def _classify_sync(self, message: str) -> str:
        prompt = self._build_prompt(message)
        interaction = self.client.interactions.create(
            model=self.settings.gemini_model,
            input=prompt,
        )
        return interaction.output_text

    def _build_prompt(self, message: str) -> str:
        return "\n\n".join(
            [
                self.system_prompt,
                "Use deterministic classification. Do not add commentary, markdown, or code fences.",
                "Return STRICT JSON only with exactly these keys:",
                json.dumps({key: DEFAULT_CLASSIFICATION[key] for key in DEFAULT_CLASSIFICATION}, indent=2),
                "Telegram message:",
                message,
            ]
        )

    def _parse_response(self, output_text: str) -> dict[str, Any] | None:
        try:
            data = json.loads(self._extract_json(output_text))
        except (TypeError, json.JSONDecodeError) as exc:
            LOGGER.warning("Unable to parse Gemini JSON: %s", exc)
            return None

        return self._validate_response(data)

    def _validate_response(self, data: Any) -> dict[str, Any] | None:
        if not isinstance(data, dict):
            LOGGER.warning("Gemini response was not a JSON object")
            return None

        missing_keys = set(JOB_SCHEMA["required"]) - set(data)
        if missing_keys:
            LOGGER.warning("Gemini response missing keys: %s", sorted(missing_keys))
            return None

        if not isinstance(data["relevant"], bool):
            LOGGER.warning("Gemini response field relevant must be boolean")
            return None

        if data["priority"] not in {"HIGH", "MEDIUM", "LOW", "IGNORE"}:
            LOGGER.warning("Gemini response has invalid priority: %s", data["priority"])
            return None

        try:
            data["score"] = int(data["score"])
        except (TypeError, ValueError):
            LOGGER.warning("Gemini response field score must be an integer")
            return None

        data["score"] = max(0, min(100, data["score"]))
        for key in ("company", "role", "experience", "location", "apply_link", "reason"):
            if not isinstance(data[key], str):
                data[key] = "" if data[key] is None else str(data[key])

        if data["priority"] == "IGNORE":
            data["relevant"] = False
        return data

    @staticmethod
    def _extract_json(output_text: str) -> str:
        text = output_text.strip()
        if text.startswith("```"):
            text = text.removeprefix("```json").removeprefix("```").strip()
            text = text.removesuffix("```").strip()

        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise json.JSONDecodeError("No JSON object found", text, 0)
        return text[start : end + 1]
