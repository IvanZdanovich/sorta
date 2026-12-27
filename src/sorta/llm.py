"""Minimal Ollama client: a schema-constrained answer from a local vision model."""
import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

URL = os.environ.get("SORTA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.environ.get("SORTA_MODEL", "gemma4:e4b")
RETRY_STATUSES = {500, 502, 503, 504}
MAX_RETRIES = 2


def _url() -> str:
    return os.environ.get("SORTA_OLLAMA_URL", URL).rstrip("/")


def _model() -> str:
    return os.environ.get("SORTA_MODEL", MODEL)


class LLMUnavailable(Exception):
    """Ollama is not running or the model is missing: stop rather than degrade silently."""


class LLMError(Exception):
    """This one answer was unusable."""


def _call(path, payload=None, timeout=180):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(_url() + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.load(res)


def check():
    url, model = _url(), _model()
    try:
        names = [m["name"] for m in _call("/api/tags", timeout=5)["models"]]
    except (OSError, ValueError) as e:
        raise LLMUnavailable(f"Ollama is not reachable at {url}. Start it with: ollama serve") from e
    if model not in names and f"{model}:latest" not in names:
        raise LLMUnavailable(f"Model {model} is not installed. Get it with: ollama pull {model}")


def ask(system: str, prompt: str, images: list[Path], schema: dict) -> dict:
    message: dict[str, Any] = {"role": "user", "content": prompt}
    if images:
        message["images"] = [base64.b64encode(p.read_bytes()).decode() for p in images]
    payload = {
        "model": _model(), "stream": False, "think": False, "format": schema, "keep_alive": "10m",
        "messages": [{"role": "system", "content": system}, message],
        "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 900},
    }
    for attempt in range(MAX_RETRIES + 1):
        try:
            answer = json.loads(_call("/api/chat", payload)["message"]["content"])
            break
        except urllib.error.HTTPError as e:
            if e.code in RETRY_STATUSES and attempt < MAX_RETRIES:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise LLMError(f"Ollama returned {e.code}: {e.read()[:200].decode(errors='replace')}") from e
        except TimeoutError as e:
            if attempt < MAX_RETRIES:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise LLMError("The local model timed out") from e
        except urllib.error.URLError as e:
            if attempt < MAX_RETRIES:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise LLMUnavailable(f"Lost connection to Ollama: {e.reason}") from e
        except ValueError as e:
            raise LLMError("The local model gave an incomplete answer") from e
    if not isinstance(answer, dict):
        raise LLMError("The local model gave an unexpected answer")
    return answer
