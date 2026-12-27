"""Starts llama.cpp's server with the chosen model when it is needed, and stops it again.

Sorta does this only at its own address (PORT). A server that the user runs at another address is never started or stopped.
"""
import atexit
import json
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request

MODEL = "ggml-org/gemma-4-E4B-it-GGUF:Q4_0"  # Hugging Face name and quantization, 5.2 GB
PORT = 8737
URL = f"http://127.0.0.1:{PORT}"
REPO = re.compile(r"[\w.-]+/[\w.-]+(:[\w.-]+)?")
LOADING = 120  # seconds a downloaded model may take to load
_lock = threading.Lock()
_running: subprocess.Popen | None = None
_model = ""  # of the running server


class NotReady(Exception):
    """The program or the model is missing, or the model cannot be loaded."""


def _program() -> str:
    found = shutil.which("llama-server")
    if not found:
        install = "brew install llama.cpp" if shutil.which("brew") else "https://github.com/ggml-org/llama.cpp/blob/master/docs/install.md"
        raise NotReady(f"llama.cpp is not installed. Get it with: {install}")
    return found


def downloaded() -> list[str]:
    """The models that llama.cpp has already downloaded."""
    listed = subprocess.run([_program(), "--cache-list"], capture_output=True, text=True, timeout=20).stdout
    return sorted(re.findall(r"(?m)^\s*\d+\.\s+(\S+/\S+)\s*$", listed))


def healthy() -> bool:
    try:
        with urllib.request.urlopen(f"{URL}/health", timeout=2) as res:
            return res.status == 200
    except (OSError, ValueError):
        return False


def _served() -> list[str]:
    try:
        with urllib.request.urlopen(f"{URL}/v1/models", timeout=5) as res:
            return [m["id"] for m in json.load(res)["data"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def _command(model: str) -> list[str]:
    if not REPO.fullmatch(model):  # it must never be read as an option
        raise NotReady(f"{model} is not a llama.cpp model name. Use one such as {MODEL}")
    return [_program(), "-hf", model, "--alias", model, "--host", "127.0.0.1", "--port", str(PORT), "-c", "8192", "-np", "1",
            "--no-ui", "--sleep-idle-seconds", "600", *(["--spec-type", "draft-mtp"] if model == MODEL else [])]  # Gemma's own speed-up


def start(model: str):
    """Have this model running at URL. Never downloads: that is several GB, so the user asks for it."""
    global _running, _model
    with _lock:
        if model != _model:  # another model was chosen
            _stop()
        if healthy():
            served = _served()
            if model not in served:
                raise NotReady(f"Port {PORT} is in use by {', '.join(served) or 'another program'}. Stop the other sorta command first")
            return
        command = _command(model)
        if model not in downloaded():
            raise NotReady(f"The model {model} is not downloaded. Get it with: sorta ai --download")
        with tempfile.TemporaryFile("w+") as log:
            _model = model
            _running = subprocess.Popen([*command, "--offline"], stdin=subprocess.DEVNULL, stdout=log, stderr=log)
            try:
                _wait(_running, LOADING)
            except NotReady as e:
                _stop()
                log.seek(0)
                errors = [line for line in log.read().splitlines() if "error" in line.lower()]
                raise NotReady(f"{e}. {errors[-1][-200:] if errors else ''}".strip()) from e


def download(model: str):
    """Fetch the model, with the progress of llama.cpp in the terminal."""
    if model in downloaded():
        return
    with _lock:
        if healthy():
            raise NotReady("Sorta is using the model right now. Stop the other sorta command first")
        process = subprocess.Popen(_command(model), stdin=subprocess.DEVNULL)
        try:
            _wait(process, None)
        finally:
            _end(process)


def _wait(process: subprocess.Popen, seconds: int | None):
    until = time.monotonic() + seconds if seconds else None
    while not healthy():
        if process.poll() is not None:
            raise NotReady("llama.cpp could not load the model")
        if until and time.monotonic() > until:
            raise NotReady("llama.cpp took too long to load the model")
        time.sleep(0.1)


def _end(process: subprocess.Popen):
    process.terminate()
    try:
        process.wait(10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def _stop():
    global _running
    if _running:
        _end(_running)
        _running = None


def stop():
    """Stop the server if this program started it."""
    with _lock:
        _stop()


atexit.register(stop)
