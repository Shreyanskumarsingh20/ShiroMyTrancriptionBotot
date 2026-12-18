"""Private CPU inference runtime for installed copies of Shiro."""
import atexit
from http.client import HTTPConnection
import json
from pathlib import Path
import secrets
import socket
import subprocess
import time

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "engine"
process = None
token = secrets.token_hex(32)
port = None


def shutdown():
    if process and process.poll() is None:
        process.kill()
        process.wait()


atexit.register(shutdown)


def start(timeout):
    global process, port
    if process and process.poll() is None:
        return
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([
        str(ENGINE / "llama-server.exe"), "-m", str(ENGINE / "prompt.gguf"),
        "--host", "127.0.0.1", "--port", str(port), "--api-key", token,
        "--reasoning", "off", "-c", "2048", "-np", "1", "--no-webui",
    ], cwd=ENGINE, creationflags=subprocess.CREATE_NO_WINDOW,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Prompt engine exited with {process.returncode}")
        conn = HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            conn.request("GET", "/health", headers={"Authorization": "Bearer " + token})
            if conn.getresponse().status == 200:
                return
        except OSError:
            pass
        finally:
            conn.close()
        time.sleep(.2)
    shutdown()
    raise TimeoutError("Prompt engine startup")


def generate(messages, schema, timeout, warm):
    start(timeout)
    if warm:
        return ""
    payload = {"messages": messages, "temperature": .1, "max_tokens": 512,
               "response_format": {"type": "json_object", "schema": schema}}
    conn = HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("POST", "/v1/chat/completions", json.dumps(payload),
                     {"Content-Type": "application/json", "Authorization": "Bearer " + token})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Prompt engine HTTP {response.status}")
        choice = json.load(response)["choices"][0]
        if choice["finish_reason"] == "length":
            raise ValueError("Truncated response")
        return choice["message"]["content"]
    finally:
        conn.close()
