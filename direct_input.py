"""Windows insertion without the clipboard or keyboard layout conversion."""
import ctypes as ct
from ctypes import wintypes as w
import time

user = ct.WinDLL("user32", use_last_error=True)


class Key(ct.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra", ct.c_size_t)]


class Mouse(ct.Structure):
    _fields_ = [("dx", w.LONG), ("dy", w.LONG), ("data", w.DWORD),
                ("flags", w.DWORD), ("time", w.DWORD), ("extra", ct.c_size_t)]


class Payload(ct.Union):
    _fields_ = [("key", Key), ("mouse", Mouse)]


class Input(ct.Structure):
    _fields_ = [("kind", w.DWORD), ("payload", Payload)]


user.SendInput.argtypes = (w.UINT, ct.POINTER(Input), ct.c_int)
user.SendInput.restype = w.UINT
user.SendMessageTimeoutW.argtypes = (w.HWND, w.UINT, w.WPARAM, ct.c_wchar_p,
                                      w.UINT, w.UINT, ct.POINTER(ct.c_size_t))
user.SendMessageTimeoutW.restype = ct.c_ssize_t


def send_keys(text=None):
    # Send complete UTF-16 pairs in one call, including surrogate pairs.
    if text is None:
        keys = [Key(13, 0, 0), Key(13, 0, 2)]
    else:
        keys = [Key(0, unit, flags) for unit in memoryview(text.encode("utf-16le")).cast("H")
                for flags in (4, 6)]
    events = (Input * len(keys))(*(Input(1, Payload(key=k)) for k in keys))
    return user.SendInput(len(events), events, ct.sizeof(Input)) == len(events)


def modifiers():
    return any(user.GetAsyncKeyState(vk) & 0x8000 for vk in (16, 17, 18, 91, 92))


def write(text, submit, target, focus, stop):
    import win32gui
    if not target or not text or "\x00" in text:
        return False
    for _ in range(100):
        if not modifiers():
            break
        time.sleep(.02)
    else:
        return False

    def safe():
        return not stop.is_set() and focus() == target and not modifiers()

    if not safe():
        return False
    hwnd = target[1]
    name = win32gui.GetClassName(hwnd).lower()
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if name == "edit" or name.startswith("richedit"):
        # EM_REPLACESEL preserves the caret/selection and creates an undo step.
        if win32gui.GetWindowLong(hwnd, -16) & 0x800:  # ES_READONLY
            return False
        result = ct.c_size_t()
        if not safe() or not user.SendMessageTimeoutW(
                hwnd, 0x00C2, 1, text.replace("\n", "\r\n"), 2, 1000, ct.byref(result)):
            return False
    else:
        # A Unicode line separator avoids pressing Enter in a chat or shell.
        text = text.replace("\n", "\u2028").replace("\t", "    ")
        for start in range(0, len(text), 24):
            if not safe() or not send_keys(text[start:start+24]):
                return False
            time.sleep(.01)
    if submit and safe():
        return send_keys()
    return True
