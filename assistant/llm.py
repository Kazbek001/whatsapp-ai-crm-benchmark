"""Intent + case_ref classifier backed by a local llama.cpp server (OpenAI-style API)."""

import json
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .labels import INTENTS
from .types import ClassificationError, Prediction, validate

PROMPT_FILE = Path(__file__).resolve().parents[1] / "docs" / "prompt.txt"
SCHEMA = {
    "type": "object",
    "properties": {"intent": {"enum": list(INTENTS)}, "case_ref": {"type": "string"}},
    "required": ["intent", "case_ref"],
    "additionalProperties": False,
}


class LlamaCppClassifier:
    """Use the historical request format with strict response validation."""

    def __init__(
        self,
        endpoint="http://127.0.0.1:8090/v1/chat/completions",
        temperature=0.0,
        seed=42,
        max_tokens=40,
        timeout=30.0,
        prompt=None,
    ):
        self.endpoint = endpoint
        self.temperature = temperature
        self.seed = seed
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.prompt = prompt or PROMPT_FILE.read_text(encoding="utf-8").strip()

    def classify(self, text: str) -> Prediction:
        if not isinstance(text, str):
            raise TypeError("message must be a string")
        payload = {
            "model": "qwen",
            "messages": [{"role": "system", "content": self.prompt}, {"role": "user", "content": text}],
            "response_format": {"type": "json_object", "schema": SCHEMA},
            "temperature": self.temperature,
            "seed": self.seed,
            "max_tokens": self.max_tokens,
            "cache_prompt": True,
        }
        try:
            request = Request(
                self.endpoint,
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(request, timeout=self.timeout) as response:
                content = response.read().decode("utf-8")
        except HTTPError as exc:
            exc.close()
            raise ClassificationError("http", str(exc.code)) from exc
        except (OSError, HTTPException, ValueError) as exc:
            cause = exc.reason if isinstance(exc, URLError) else exc
            kind = "timeout" if isinstance(cause, TimeoutError) else "transport"
            raise ClassificationError(kind, str(exc)) from exc
        try:
            body = json.loads(content)
            choices = body["choices"]
            if not isinstance(choices, list) or len(choices) != 1:
                raise ValueError("expected exactly one choice")
            choice = choices[0]
            raw = choice["message"]["content"]
            if choice.get("finish_reason") not in (None, "stop"):
                raise ValueError("incomplete generation")
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            raise ClassificationError("envelope", str(exc), content[:2048]) from exc
        return self._parse(raw)

    @staticmethod
    def _parse(raw: str) -> Prediction:
        if not isinstance(raw, str) or not raw.strip():
            raise ClassificationError("schema", "missing text content")
        try:
            data = json.loads(raw, object_pairs_hook=_unique_object)
            if not isinstance(data, dict) or set(data) != {"intent", "case_ref"}:
                raise ValueError("expected only intent and case_ref")
            return validate(Prediction(**data))
        except (ValueError, RecursionError) as exc:
            raise ClassificationError("json", str(exc), raw[:2048]) from exc
        except ClassificationError as exc:
            exc.raw = raw[:2048]
            raise


def _unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result
