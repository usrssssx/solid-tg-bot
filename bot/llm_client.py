import json
from dataclasses import dataclass
from typing import Optional

import aiohttp


SYSTEM_PROMPT = (
    "You are a classifier/assistant. Return ONLY a JSON object with keys: "
    "verdict and text. verdict must be 'answer' or 'operator'. "
    "If verdict is 'operator', text must be null. "
    "If verdict is 'answer', text must be the final answer to the user."
)


@dataclass(frozen=True)
class LLMResult:
    verdict: str
    text: Optional[str]
    raw: str


class LLMClient:
    def __init__(self, url: str, model: str, timeout_sec: int = 15) -> None:
        self.url = url
        self.model = model
        self.timeout_sec = timeout_sec

    async def classify(self, user_text: str) -> LLMResult:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0.2,
        }

        timeout = aiohttp.ClientTimeout(total=self.timeout_sec)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(self.url, json=payload) as resp:
                body = await resp.text()
                if resp.status >= 400:
                    raise RuntimeError(f"LLM HTTP {resp.status}: {body}")

        content = _extract_content(body)
        parsed = _parse_json(content)
        verdict = parsed.get("verdict")
        text = parsed.get("text")

        if verdict not in ("answer", "operator"):
            raise RuntimeError(f"Bad verdict: {verdict}")
        if verdict == "operator":
            return LLMResult(verdict=verdict, text=None, raw=content)
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError("Empty answer text")
        return LLMResult(verdict=verdict, text=text.strip(), raw=content)


def _extract_content(raw_response_text: str) -> str:
    try:
        data = json.loads(raw_response_text)
        return data["choices"][0]["message"]["content"]
    except Exception:
        return raw_response_text


def _parse_json(content: str) -> dict:
    try:
        return json.loads(content)
    except Exception:
        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(content[start : end + 1])
        raise
