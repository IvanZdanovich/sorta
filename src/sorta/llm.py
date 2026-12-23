"""Minimal Ollama client: a schema-constrained answer from a local vision model."""
import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

URL = os.environ.get("SORTA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.environ.get("SORTA_MODEL", "gemma4:e4b")


class LLMUnavailable(Exception):
    """Ollama is not running or the model is missing: stop rather than degrade silently."""


class LLMError(Exception):
    """This one answer was unusable."""


def _call(path, payload=None, timeout=180):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(URL + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.load(res)


def check():
    try:
        names = [m["name"] for m in _call("/api/tags", timeout=5)["models"]]
    except (OSError, ValueError) as e:
        raise LLMUnavailable(f"Ollama is not reachable at {URL}. Start it with: ollama serve") from e
    if MODEL not in names and f"{MODEL}:latest" not in names:
        raise LLMUnavailable(f"Model {MODEL} is not installed. Get it with: ollama pull {MODEL}")


def ask(system: str, prompt: str, images: list[Path], schema: dict) -> dict:
    message = {"role": "user", "content": prompt}
    if images:
        message["images"] = [base64.b64encode(p.read_bytes()).decode() for p in images]
    payload = {
        "model": MODEL, "stream": False, "think": False, "format": schema, "keep_alive": "10m",
        "messages": [{"role": "system", "content": system}, message],
        "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 900},
    }
    try:
        answer = json.loads(_call("/api/chat", payload)["message"]["content"])
    except urllib.error.HTTPError as e:
        raise LLMError(f"Ollama returned {e.code}: {e.read()[:200].decode(errors='replace')}") from e
    except TimeoutError as e:
        raise LLMError("The local model timed out") from e
    except urllib.error.URLError as e:
        raise LLMUnavailable(f"Lost connection to Ollama: {e.reason}") from e
    except ValueError as e:
        raise LLMError("The local model gave an incomplete answer") from e
    if not isinstance(answer, dict):
        raise LLMError("The local model gave an unexpected answer")
    return answer
