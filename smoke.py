"""Offline speech smoke test using a generated Windows voice sample."""
import argparse
import tempfile
import time
from pathlib import Path
import tomllib
from win32com.client import Dispatch
import smart_voice_prompter as bot

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--full", action="store_true", help="Also run both local rewrites")
args = parser.parse_args()
cfg = tomllib.loads(bot.CONFIG.read_text(encoding="utf-8-sig"))
settings = cfg["speech"]
model = bot.load_asr(settings)
with tempfile.TemporaryDirectory() as folder:
    path = str(Path(folder) / "test.wav")
    voice = Dispatch("SAPI.SpVoice")
    stream = Dispatch("SAPI.SpFileStream")
    stream.Open(path, 3, False)
    voice.AudioOutputStream = stream
    voice.Speak("Please schedule a meeting for Friday morning.")
    stream.Close()
    start = time.perf_counter()
    raw = bot.transcribe(model, path, settings)
    print(f"Speech ({time.perf_counter()-start:.2f}s)", raw)
    if not all(word in raw.lower() for word in ("meeting", "friday", "morning")):
        raise SystemExit("Speech test failed")
    if args.full:
        for mode in bot.PROMPTS:
            start = time.perf_counter()
            text, _ = bot.refine(raw, mode, cfg, startup=True)
            print(f"{mode} ({time.perf_counter()-start:.2f}s)", text)
            if not text or "friday" not in text.lower():
                raise SystemExit(f"{mode} lost the day of the meeting")

        stream.Open(path, 3, False)
        voice.AudioOutputStream = stream
        voice.Speak("Create a login page. Make sure it has dark mode and email validation.")
        stream.Close()
        raw = bot.transcribe(model, path, settings)
        text, _ = bot.refine(raw, "prompt", cfg, startup=True)
        print("Spoken request", raw, "Formatted prompt", text, sep="\n")
        if not all(term in text.lower() for term in ("task", "requirements", "dark", "email")):
            raise SystemExit("Prompt lost a requirement")
