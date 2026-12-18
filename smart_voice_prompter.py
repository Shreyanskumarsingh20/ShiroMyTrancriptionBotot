"""TalkBot for Windows. Only --download can fetch speech weights."""
import argparse
from contextlib import contextmanager
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import queue
import re
import sys
import threading
import time
import tomllib
from prompting import SCHEMA, prompt_messages, unpack, format_prompt, faithful

CONFIG = Path(__file__).with_name("talkbot.toml")
PROMPTS = ("clean", "prompt")
COMMAND = re.compile(r"[,;\s]*\bsend\s+prompt[.!?]*\s*$", re.I)
TIME_CORRECTION = re.compile(
    r"\b(at|by|until|from)\s+(?:\d{1,2}(?::\d{2})?|one|two|three|four|five|six|"
    r"seven|eight|nine|ten|eleven|twelve)(?:\s*[ap]\.?m\.?)?[,.\s]+"
    r"(?:actually[,\s]+)?make that\s+(?=\w)", re.I)


def prepare(body):
    body = re.sub(r"^(?:(?:um+|uh+)\b[,\s]*)+", "", body, flags=re.I)
    return TIME_CORRECTION.sub(r"\1 ", body).strip()


def split_command(raw, enabled):
    body, count = COMMAND.subn("", raw.strip()) if enabled else (raw.strip(), 0)
    return body.strip(), bool(body.strip() and count)


def chat(settings, mode, body, warm=False, startup=False):
    model = settings["model"]
    if "cloud" in model.lower() or "/" in model:
        raise ValueError("Use a local Ollama model tag")
    payload = {
        "model": model, "stream": False, "think": False,
        "keep_alive": settings["keep_alive"],
        "options": {"temperature": 0.1, "num_ctx": 2048, "num_predict": 1 if warm else 512},
        "messages": prompt_messages(body),
        "format": SCHEMA,
    }
    timeout = settings["startup_timeout"] if warm or startup else settings["timeout"]
    if (CONFIG.parent / "engine").is_dir():
        from bundled_engine import generate
        result = generate(payload["messages"], SCHEMA, timeout, warm)
        return result if warm else unpack(result, body)
    conn = HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        conn.request("POST", "/api/chat", json.dumps(payload), {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Ollama HTTP {response.status}")
        data = json.load(response)
        if not warm and data.get("done_reason") == "length":
            raise ValueError("Incomplete rewrite")
        content = data["message"]["content"].strip()
        return content if warm else unpack(content, body)
    finally:
        conn.close()


def numbers(text):
    words = "zero one two three four five six seven eight nine ten eleven twelve".split()
    values = set(re.findall(r"\d+", text))
    tokens = set(re.findall(r"\w+", text.lower()))
    return values | {str(i) for i, word in enumerate(words) if word in tokens}


def refine(raw, mode, cfg, startup=False, notify=None):
    if mode == "clean":
        # Whisper is the final output. Questions and commands are literal speech.
        return raw.strip(), False
    body, submit = split_command(raw, cfg["controls"]["auto_enter"])
    body = prepare(body)
    if not body:
        return "", False
    try:
        result = chat(cfg["rewrite"], mode, body, startup=startup)
        if result and "\x00" not in result:
            if (len(result) > len(body) * 1.6 + 12 or
                    re.search(r"(?m)^\s*(?:\x60{3}|def \w+\(|import \w+|function \w+\()", result)
                    or numbers(result) != numbers(body)):
                raise ValueError("Unreliable rewrite")
            if not faithful(body, result):
                raise ValueError("Changed constraints")
            result = format_prompt(result)
            if notify:
                notify("offline", False)
            return result, submit
    except Exception as exc:
        print("Ollama unavailable or incomplete:", type(exc).__name__)
    if notify:
        notify("offline", True)
    print("Using speech with basic formatting and no automatic Enter.")
    return format_prompt(body), False


def load_asr(settings):
    os.environ["HF_HUB_OFFLINE"] = "1"
    from faster_whisper import WhisperModel
    speech_dir = CONFIG.parent / "speech"
    return WhisperModel(str(speech_dir) if speech_dir.is_dir() else settings["model"], device=settings["device"],
                        compute_type=settings["compute"], local_files_only=True)


def transcribe(model, audio, settings):
    segments, _ = model.transcribe(audio, language="en", beam_size=3, vad_filter=True,
                                   condition_on_previous_text=False,
                                   initial_prompt=settings["vocabulary"] or None)
    return " ".join(s.text.strip() for s in segments).strip()


class Capture:
    """One key owns each utterance. Busy presses stay ignored until released."""
    def __init__(self, seconds, notify=lambda *args: None):
        self.notify = notify
        self.level = 0
        self.bindings = {}
        self.limit = 16000 * seconds
        self.lock = threading.Lock()
        self.jobs = queue.Queue(maxsize=1)
        self.down = set()
        self.active = None
        self.busy = False

    def key(self, mode, pressed, target):
        with self.lock:
            if pressed:
                if mode in self.down:
                    return
                self.down.add(mode)
                if not target:
                    self.notify("hint", "Click inside a text field first")
                    print("Key detected. Click inside a text box and try again.", flush=True)
                    return
                if self.active or self.busy:
                    print("Please wait until processing finishes.", flush=True)
                    return
                self.active, self.target = mode, target
                self.frames, self.parts, self.invalid = 0, [], False
                self.notify("listen", mode)
                print("Listening", mode, flush=True)
            else:
                self.down.discard(mode)
                if self.active != mode:
                    return
                self.active = None
                self.level = 0
                if self.invalid or not self.parts or target != self.target:
                    self.notify("hint", "Focus changed" if target != self.target else
                                "Try a shorter recording" if self.invalid else "Hold while speaking")
                    print("Discarded. Check focus, audio input and duration.")
                else:
                    self.busy = True
                    self.notify("work", "Transcribing…")
                    self.jobs.put_nowait((mode, self.parts, target, time.perf_counter()))
                self.parts = []

    def audio(self, data, frames, timing, status):
        with self.lock:
            if self.active:
                self.frames += frames
                if status or self.frames > self.limit:
                    self.invalid = True
                if not self.invalid:
                    self.parts.append(data.copy())
                    if hasattr(data, "max"):
                        self.level = min(1., max(float(data.max()), -float(data.min())) * 6)


def focus():
    import ctypes
    from ctypes import wintypes as w

    class Info(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND),
                    ("focused", w.HWND), ("rest", w.HWND * 4), ("caret", w.RECT)]
    info = Info(ctypes.sizeof(Info))
    if ctypes.windll.user32.GetGUIThreadInfo(0, ctypes.byref(info)) and info.focused:
        return info.active, info.focused
    return None


@contextmanager
def clipboard(cb):
    for attempt in range(10):
        try:
            cb.OpenClipboard()
            break
        except Exception:
            if attempt == 9:
                raise
            time.sleep(.02)
    try:
        yield
    finally:
        cb.CloseClipboard()


def type_at_cursor(text, submit, target):
    from direct_input import write
    return write(text, submit, target, focus, stop)


def run(cfg, model, preview, view=None):
    from shortcuts import hotkeys
    import numpy as np
    import sounddevice as sd
    controls = cfg["controls"]
    notify = view.post if view else lambda *args: None
    capture = Capture(controls["max_seconds"], notify)
    if view:
        view.capture = capture
    notify("load", "Warming up AI…")
    try:
        print("Warming up Ollama. First launch can take several minutes.", flush=True)
        chat(cfg["rewrite"], "prompt", "Hello", warm=True)
        print("Ollama ready.")
    except Exception as exc:
        notify("offline", True)
        print("Warmup failed. Will retry per utterance.", type(exc).__name__)
    notify("load", "Starting microphone…")
    with sd.InputStream(device=cfg["speech"].get("microphone"), channels=1, samplerate=16000,
                        dtype="float32", callback=capture.audio):
        target_reader = (lambda: True) if preview else focus
        with hotkeys(controls, capture, target_reader, stop):
            notify("ready", capture.bindings)
            print("Ready. Hold a shortcut while speaking. Release to type." if not preview
                  else "Ready. Preview only. Release to display text here.", flush=True)
            while not stop.is_set():
                try:
                    mode, parts, target, start = capture.jobs.get(timeout=.1)
                except queue.Empty:
                    continue
                try:
                    audio = np.concatenate(parts).ravel()
                    print(f"Processing {len(audio)/16000:.1f}s of audio...", flush=True)
                    raw = transcribe(model, audio, cfg["speech"])
                    if not raw:
                        notify("hint", "No speech heard · Check mic")
                        print("No speech detected. Check microphone volume or try a longer phrase.", flush=True)
                        continue
                    mid = time.perf_counter()
                    if mode == "prompt":
                        notify("work", "Building prompt…")
                    text, submit = refine(raw, mode, cfg, notify=notify)
                    print(f"Speech {mid-start:.2f}s | Rewrite {time.perf_counter()-mid:.2f}s")
                    if not text:
                        notify("hint", "Try a longer phrase")
                        continue
                    if stop.is_set():
                        continue
                    notify("result", text)
                    if preview:
                        print(text)
                        notify("hint", "Preview ready · Copy last")
                    elif not type_at_cursor(text, submit, target):
                        notify("hint", "Typing stopped · Copy last")
                        print("Typing cancelled.")
                    else:
                        notify("hint", "Typing complete")
                except Exception as exc:
                    notify("hint", "Try again · " + type(exc).__name__)
                    print("Utterance failed:", type(exc).__name__)
                finally:
                    with capture.lock:
                        capture.busy = False



stop = threading.Event()


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    for option in ("download", "devices", "check", "preview"):
        group.add_argument("--" + option, action="store_true")
    group.add_argument("--file", help="Transcribe a local recording without pasting")
    parser.add_argument("--mode", choices=PROMPTS, default="clean")
    args = parser.parse_args()
    cfg = tomllib.loads(CONFIG.read_text(encoding="utf-8-sig"))
    speech = cfg["speech"]
    if args.download:
        from faster_whisper.utils import download_model
        print(download_model(speech["model"]))
        return
    if args.devices:
        import sounddevice as sd
        print(sd.query_devices())
        return
    print("Loading", speech["model"], flush=True)
    model = load_asr(speech)
    if args.file:
        print(refine(transcribe(model, args.file, speech), args.mode, cfg)[0])
    elif args.check:
        import sounddevice as sd
        import numpy as np
        import direct_input, win32clipboard
        print("Speech loaded. Silence test:", not transcribe(model, np.zeros(32000, np.float32), speech))
        failures = 0
        for label, test in [
            ("Microphone format", lambda: sd.check_input_settings(device=speech.get("microphone"),
                 channels=1, samplerate=16000, dtype="float32")),
            ("Ollama", lambda: chat(cfg["rewrite"], "prompt", "Um, hello there.", startup=True))]:
            try:
                print(label, test() or "OK")
            except Exception as exc:
                failures += 1
                print(label, exc)
        return int(bool(failures))
    else:
        import win32event, win32api
        mutex = win32event.CreateMutex(None, False, r"Local\TalkBotDictation")
        if win32api.GetLastError() == 183:
            raise SystemExit("TalkBot is already running.")
        run(cfg, model, args.preview)


if __name__ == "__main__":
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(os.devnull, "w")
    else:
        sys.stdout.reconfigure(errors="backslashreplace")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
