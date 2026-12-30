"""Client for a vision model that runs on this computer: llama.cpp (which Sorta starts itself), Ollama, LM Studio or another OpenAI-compatible server."""
import base64
import ipaddress
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from . import llama

PROVIDERS = {  # name, usual address
    "llama.cpp": ("llama.cpp", llama.URL), "ollama": ("Ollama", "http://127.0.0.1:11434"),
    "lmstudio": ("LM Studio", "http://127.0.0.1:1234"), "openai": ("Another OpenAI-compatible server", "http://127.0.0.1:8000"),
}
MODELS = {"llama.cpp": llama.MODEL, "ollama": "gemma4:e4b"}  # used unless another is chosen
RETRY_STATUSES = {500, 502, 503, 504}
MAX_RETRIES = 2
_told: set[tuple[str, str]] = set()  # servers and models that ignore the schema unless the prompt repeats it
_chosen: dict[str, str] = {}  # what the user saved; the environment goes first


def fixed() -> dict[str, str]:
    """Choices made in the environment, which the saved ones cannot change."""
    found = dict(provider=os.environ.get("SORTA_PROVIDER"), url=os.environ.get("SORTA_AI_URL") or os.environ.get("SORTA_OLLAMA_URL"),
                 model=os.environ.get("SORTA_MODEL"))
    return {key: value for key, value in found.items() if value}


def current() -> dict[str, str]:
    choice = {**_chosen, **fixed()}
    provider = choice.get("provider", "")
    if provider not in PROVIDERS:  # settings from before there was a choice mean Ollama
        old = os.environ.get("SORTA_OLLAMA_URL") or "/" not in (choice.get("model") or "/")
        provider = "ollama" if old else "llama.cpp"
    url = (choice.get("url") or PROVIDERS[provider][1]).rstrip("/")
    default = "" if provider == "llama.cpp" and url != llama.URL else MODELS.get(provider, "")  # the user's own server has its own model
    return dict(provider=provider, url=url, model=choice.get("model") or default)


def managed() -> bool:
    """Whether Sorta itself starts and stops the server."""
    return current()["provider"] == "llama.cpp" and current()["url"] == llama.URL


def ready():
    """Start the server if that is Sorta's job."""
    if managed():
        try:
            llama.start(current()["model"])
        except (llama.NotReady, OSError, subprocess.SubprocessError) as e:
            raise LLMUnavailable(str(e)) from e


def configure(saved: dict | None):
    """Use these saved choices from now on, in the whole program."""
    global _chosen
    _chosen = {k: str(v) for k, v in (saved or {}).items() if k in ("provider", "url", "model")}


def checked(provider: str, url: str = "", model: str = "") -> dict[str, str]:
    """A choice that may be saved. Only servers on this computer, because file contents are sent there."""
    if provider not in PROVIDERS:
        raise ValueError(f"Choose one of: {', '.join(PROVIDERS)}")
    url = (url.strip() or PROVIDERS[provider][1]).rstrip("/").removesuffix("/v1")
    parts = urlsplit(url)
    host = parts.hostname or ""
    try:
        local = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        local = False
    if parts.scheme not in ("http", "https") or not local or parts.path or parts.query or parts.username:
        raise ValueError("Give an address on this computer, such as http://127.0.0.1:8080. File contents never leave it")
    return dict(provider=provider, url=url, model=model.strip())


class LLMUnavailable(Exception):
    """The server is not running or the model is missing: stop rather than degrade silently."""


class LLMError(Exception):
    """This one answer was unusable."""


class Unfinished(LLMError):
    """The answer is not JSON, or was cut off."""


def _call(path, payload=None, timeout=180):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(current()["url"] + path, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return json.load(res)


def label() -> str:
    return PROVIDERS[current()["provider"]][0]


def models() -> list[str]:
    """The models the server offers."""
    now = current()
    start = "ollama serve" if now["provider"] == "ollama" else "llama-server -hf <model>" if now["provider"] == "llama.cpp" else ""
    if managed():
        try:
            return llama.downloaded()
        except (llama.NotReady, OSError, subprocess.SubprocessError) as e:
            raise LLMUnavailable(str(e)) from e
    try:
        if now["provider"] == "ollama":
            return sorted(m["name"] for m in _call("/api/tags", timeout=5)["models"])
        return sorted(m["id"] for m in _call("/v1/models", timeout=5)["data"])
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise LLMUnavailable(f"{label()} is not reachable at {now['url']}. Start it" + (f" with: {start}" if start else " first")) from e


def model_name() -> str:
    """The model in use. A server that has only one needs no choice."""
    now = current()
    if now["model"]:
        return now["model"]
    found = models()
    if not found:
        raise LLMUnavailable(f"{label()} has no model loaded")
    return found[0]


def check():
    """Raise LLMUnavailable unless files can be read now."""
    ready()
    installed()


def installed():
    """Raise LLMUnavailable if the server or its model is missing. Starts nothing."""
    model, names = model_name(), models()
    if model not in names and f"{model}:latest" not in names:
        hint = f"Get it with: ollama pull {model}" if current()["provider"] == "ollama" else "Get it with: sorta ai --download" if managed() else f"It offers: {', '.join(names) or 'nothing'}"
        raise LLMUnavailable(f"Model {model} is not installed in {label()}. {hint}")


def sees_pictures() -> bool | None:
    """Whether the model can look at pictures; None if the server does not say."""
    try:
        if current()["provider"] == "ollama":
            return "vision" in _call("/api/show", {"model": model_name()}, timeout=5)["capabilities"]
        if current()["provider"] == "llama.cpp":
            return bool(_call("/props", timeout=5)["modalities"]["vision"])
    except (OSError, ValueError, KeyError, TypeError, LLMUnavailable):
        pass
    return None


@lru_cache(maxsize=8)
def _blind(url: str, model: str) -> bool:
    return sees_pictures() is False


def blind() -> bool:
    """Whether the model is known not to see pictures. Asked once for each model."""
    return _blind(current()["url"], current()["model"])


def _request(system: str, prompt: str, images: list[Path], schema: dict) -> tuple[str, dict]:
    """The path and body of a question, in the words of the server."""
    pictures = [base64.b64encode(p.read_bytes()).decode() for p in images]
    if current()["provider"] == "ollama":
        message: dict[str, Any] = {"role": "user", "content": prompt} | ({"images": pictures} if pictures else {})
        return "/api/chat", {
            "model": model_name(), "stream": False, "think": False, "format": schema, "keep_alive": "10m",
            "messages": [{"role": "system", "content": system}, message],
            "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 900}}
    content: Any = prompt
    if pictures:
        content = [{"type": "text", "text": prompt}, *({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{p}"}} for p in pictures)]
    # llama.cpp needs the budget too: Gemma 4 thinks about some files although thinking is off, which takes three times as long
    budget = {"thinking_budget_tokens": 0} if current()["provider"] == "llama.cpp" else {}
    return "/v1/chat/completions", budget | {
        "model": model_name(), "stream": False, "temperature": 0, "max_tokens": 900, "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}


def _fits(answer, schema: dict) -> bool:
    """Whether an answer has the parts and types of the schema. Some servers do not enforce it for every model."""
    if not isinstance(answer, dict):
        return False
    kinds: dict[str, type] = {"string": str, "array": list}
    for name, part in schema.get("properties", {}).items():
        value = answer.get(name)
        if not isinstance(value, kinds.get(part.get("type"), object)) or "enum" in part and value not in part["enum"]:
            return False
        if isinstance(value, list) and not all(isinstance(v, str) for v in value):
            return False
    return True


def _content(reply) -> dict:
    try:
        text = reply["message"]["content"] if "message" in reply else reply["choices"][0]["message"]["content"]
        text = re.sub(r"(?s)^\s*<think>.*?</think>", "", text).strip()
        answer = json.loads(re.sub(r"(?s)^```(?:json)?\s*(.*?)\s*```$", r"\1", text))
        return json.loads(json.dumps(answer, ensure_ascii=False).encode(errors="ignore"))  # without halves of an emoji, which cannot be stored
    except (KeyError, IndexError, TypeError) as e:
        raise ValueError("no answer") from e


def ask(system: str, prompt: str, images: list[Path], schema: dict) -> dict:
    """The answer of the model in the shape of the schema. A model that ignores the schema is told it in words, from then on."""
    who = (current()["url"], current()["model"])
    in_words = f"{system}\nAnswer only with JSON that follows this schema, with every property:\n{json.dumps(schema, ensure_ascii=False)}"
    if who not in _told:
        try:
            answer = _ask(system, prompt, images, schema)
        except Unfinished:
            answer = {}
        if _fits(answer, schema):
            return answer
    answer = _ask(in_words, prompt, images, schema)
    if not _fits(answer, schema):
        raise LLMError("The local model gave an unusable answer")
    _told.add(who)
    return answer


def _ask(system: str, prompt: str, images: list[Path], schema: dict) -> dict:
    path, payload = _request(system, prompt, images if images and not blind() else [], schema)
    for attempt in range(MAX_RETRIES + 1):
        try:
            answer = _content(_call(path, payload))
            break
        except urllib.error.HTTPError as e:
            if e.code in RETRY_STATUSES and attempt < MAX_RETRIES:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise LLMError(f"{label()} returned {e.code}: {e.read()[:200].decode(errors='replace')}") from e
        except TimeoutError as e:
            if attempt < MAX_RETRIES:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise LLMError("The local model timed out") from e
        except (urllib.error.URLError, ConnectionError) as e:
            if attempt < MAX_RETRIES:
                time.sleep(0.5 * (attempt + 1))
                ready()  # another sorta command may have stopped the server it had started
                continue
            raise LLMUnavailable(f"Lost connection to {label()}: {getattr(e, 'reason', e)}") from e
        except ValueError as e:
            raise Unfinished("The local model gave an incomplete answer") from e
    if not isinstance(answer, dict):
        raise LLMError("The local model gave an unexpected answer")
    return answer
