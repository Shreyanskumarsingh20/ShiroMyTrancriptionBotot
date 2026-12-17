import ctypes
from threading import Event
import unittest
from unittest.mock import patch
import win32gui
import direct_input as direct


class TypingTests(unittest.TestCase):
    @patch.object(direct, "modifiers", return_value=False)
    def test_native_caret(self, _):
        user = ctypes.windll.user32
        hwnd = win32gui.CreateWindowEx(0, "EDIT", "before  after", 0x80000004,
                                      0, 0, 300, 100, 0, 0, 0, None)
        try:
            target = (hwnd, hwnd)
            win32gui.SendMessage(hwnd, 0xB1, 7, 7)
            seq = user.GetClipboardSequenceNumber()
            self.assertTrue(direct.write("What time is it?\nParis", False, target, lambda: target, Event()))
            self.assertEqual(win32gui.GetWindowText(hwnd), "before What time is it?\r\nParis after")
            self.assertEqual(seq, user.GetClipboardSequenceNumber())
        finally:
            win32gui.DestroyWindow(hwnd)

    @patch.object(direct.user, "SendInput")
    def test_unicode(self, send):
        send.side_effect = lambda count, events, size: count
        self.assertTrue(direct.send_keys("A\u20b9\U0001f60a"))
        count, events, size = send.call_args.args
        self.assertEqual(size, 40 if ctypes.sizeof(ctypes.c_void_p)==8 else 28)
        self.assertEqual(count, 8)
        self.assertEqual([e.payload.key.scan for e in events[::2]], [65, 8377, 0xd83d, 0xde0a])
        self.assertEqual([e.payload.key.flags for e in events], [4,6]*4)

    @patch.object(direct, "modifiers", return_value=False)
    @patch("win32gui.GetClassName", return_value="Chrome_WidgetWin_1")
    @patch.object(direct, "send_keys", return_value=True)
    def test_focus_change(self, send, *_):
        target=(1,2)
        targets=iter([target,target,(3,4)])
        self.assertFalse(direct.write("a"*50, True, target, lambda: next(targets), Event()))
        send.assert_called_once_with("a"*24)
