"""Windows global hotkeys. Register only the shortcuts TalkBot uses."""
import ctypes
from ctypes import wintypes
import threading
from contextlib import contextmanager

user = ctypes.WinDLL("user32", use_last_error=True)
WM_HOTKEY = 0x0312
NO_REPEAT = 0x4000
CTRL_ALT = 3


def virtual_key(name):
    name = name.upper()
    if name.startswith("F") and name[1:].isdigit() and 1 <= int(name[1:]) <= 24:
        return 111 + int(name[1:])
    if len(name) == 1 and name.isascii() and name.isalnum():
        return ord(name)
    if name in ("PAUSE", "SCROLLLOCK", "INSERT"):
        return {"PAUSE": 19, "SCROLLLOCK": 145, "INSERT": 45}[name]
    raise ValueError(f"Unsupported key {name}. Use F1 through F24.")


def listen(bindings, capture, focus, stop):
    held = {}
    msg = wintypes.MSG()
    while not stop.wait(.01):
        while user.PeekMessageW(ctypes.byref(msg), None, WM_HOTKEY, WM_HOTKEY, 1):
            index = msg.wParam
            if index not in bindings:
                continue
            mode, vk = bindings[index]
            if mode == "quit":
                stop.set()
                return
            if not held:
                held[index] = (mode, vk)
                capture.key(mode, True, focus())
        for index, (mode, vk) in list(held.items()):
            if not user.GetAsyncKeyState(vk) & 0x8000:
                del held[index]
                capture.key(mode, False, focus())


@contextmanager
def hotkeys(controls, capture, focus, stop):
    ready = threading.Event()
    failures = []
    def worker():
        registered = {}
        try:
            keys = [(mode, 0, controls[mode]) for mode in ("clean", "prompt")]
            keys += [("clean", CTRL_ALT, "J"), ("prompt", CTRL_ALT, "K"),
                     ("quit", CTRL_ALT, "F12")]
            for index, (mode, mods, key) in enumerate(keys, 1):
                vk = virtual_key(key)
                label = ("Ctrl+Alt+" if mods else "") + key.upper()
                if user.RegisterHotKey(None, index, NO_REPEAT | mods, vk):
                    registered[index] = mode, vk
                    capture.bindings.setdefault(mode, []).append(label)
                    print(label, "-", mode, flush=True)
                else:
                    print(label, "unavailable:", ctypes.WinError(ctypes.get_last_error()), flush=True)
            if not any(mode != "quit" for mode, _ in registered.values()):
                raise RuntimeError("No dictation shortcut available. Close other copies or change keys.")
            ready.set()
            listen(registered, capture, focus, stop)
        except Exception as exc:
            failures.append(exc)
            stop.set()
        finally:
            for index in registered:
                user.UnregisterHotKey(None, index)
            ready.set()

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    try:
        ready.wait()
        if not failures:
            yield
    finally:
        stop.set()
        thread.join()
        if failures:
            raise failures[0]
