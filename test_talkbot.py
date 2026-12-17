import unittest
from unittest.mock import patch, Mock
import smart_voice_prompter as bot

CFG = {"controls": {"auto_enter": True}, "rewrite": {}}


class Tests(unittest.TestCase):
    def test_command(self):
        for text in ("Hello, SEND prompt!", "Hello send prompt..."):
            self.assertEqual(bot.split_command(text, True), ("Hello", True))
        for text in ("send prompt later", "resend prompt", "Hello"):
            self.assertEqual(bot.split_command(text, True), (text, False))
        self.assertEqual(bot.split_command("send prompt", True), ("", False))
        self.assertEqual(bot.split_command("send prompt", False), ("send prompt", False))

    @patch.object(bot, "chat")
    def test_rewrite(self, chat):
        chat.return_value = "Draft it."
        self.assertEqual(bot.refine("draft it send prompt", "prompt", CFG), ("Task\nDraft it.", True))
        chat.assert_called_once_with({}, "prompt", "draft it", startup=False)
        chat.reset_mock()
        for text in ("What time is it?", "Um, meet at four, actually make that five.", "test send prompt"):
            self.assertEqual(bot.refine(text, "clean", CFG), (text, False))
        chat.assert_not_called()

    def test_repeat_and_busy(self):
        c = bot.Capture(1)
        c.key("clean", True, 1)
        c.audio([1], 1, None, False)
        c.key("clean", True, 1)
        c.key("prompt", True, 1)
        c.key("prompt", False, 1)
        c.key("clean", False, 1)
        self.assertEqual(c.jobs.get_nowait()[:3], ("clean", [[1]], 1))
        c.key("prompt", True, 1)
        c.busy = False
        c.key("prompt", True, 1)
        self.assertIsNone(c.active)

    def test_discard(self):
        for frames, error, target in [(16001, False, 1), (100, True, 1), (100, False, 2)]:
            c = bot.Capture(1)
            c.key("prompt", True, 1)
            c.audio([1], frames, None, error)
            c.key("prompt", False, target)
            self.assertTrue(c.jobs.empty())

    @patch.object(bot, "focus", return_value=2)
    def test_changed_target(self, focus):
        self.assertFalse(bot.type_at_cursor("text", True, 1))

    def test_end_to_end_simulated(self):
        import numpy as np
        sd, model = Mock(), Mock()
        cfg = {"speech": {"vocabulary": "TalkBot"}, "controls": {
            "clean": "f8", "prompt": "f9", "max_seconds": 2, "auto_enter": True},
            "rewrite": {}}
        model.transcribe.return_value = ([Mock(text="please fix it send prompt")], None)
        from contextlib import contextmanager

        @contextmanager
        def simulate(controls, capture, focus, stop):
            capture.key("prompt", True, focus())
            capture.audio(np.zeros((8000, 1)), 8000, None, False)
            capture.key("prompt", False, focus())
            yield
        sd.InputStream.return_value = unittest.mock.MagicMock()
        with patch("shortcuts.hotkeys", simulate), patch.dict("sys.modules", {"sounddevice": sd}), \
                patch.object(bot, "focus", return_value=(1, 2)), \
                patch.object(bot, "stop") as stop, patch.object(bot, "chat", return_value="Fix it.") as chat, \
                patch.object(bot, "type_at_cursor") as typing:
            stop.is_set.side_effect = [False, False, True]
            bot.run(cfg, model, False)
            chat.assert_called_with({}, "prompt", "please fix it", startup=False)
            typing.assert_called_once_with("Task\nFix it.", True, (1, 2))


    def test_truncation(self):
        with patch.object(bot, "HTTPConnection") as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"done_reason":"length","message":{"content":"part"}}'
            cfg = {"model": "qwen3.5:0.8b", "timeout": 2, "keep_alive": "5m"}
            with self.assertRaises(ValueError):
                bot.chat(cfg, "prompt", "test")
            connection.assert_called_once_with("127.0.0.1", 11434, timeout=2)
            connection.return_value.close.assert_called_once()

    def test_time_correction(self):
        self.assertEqual(bot.prepare("Um, meet at 4 PM, actually make that 5 PM."), "meet at 5 PM.")
        self.assertEqual(bot.prepare("Meet at four, actually make that five on Friday."), "Meet at five on Friday.")
        self.assertEqual(bot.prepare("Look at this, make that bigger."), "Look at this, make that bigger.")

    @patch.object(bot, "chat")
    def test_unreliable_rewrite(self, chat):
        for reply in ("def f(): pass", "Meet at 6.", "Repeated " * 20):
            chat.return_value = reply
            self.assertEqual(bot.refine("Meet at five. Bring tea. send prompt", "prompt", CFG),
                             ("Task\nMeet at five.\n\nRequirements\n- Bring tea.", False))

    def test_native_key_events(self):
        import shortcuts
        capture, stop = Mock(), Mock()
        stop.wait.side_effect = [False, False, True]
        def message(ptr, *args):
            ptr._obj.wParam = 3
            return True
        with patch.object(shortcuts, "user") as api:
            def peek(ptr, *args):
                if api.PeekMessageW.call_count == 1:
                    return message(ptr)
                return False
            api.PeekMessageW.side_effect = peek
            api.GetAsyncKeyState.side_effect = [0x8000, 0]
            shortcuts.listen({3: ("clean", 74)}, capture, lambda: 42, stop)
        self.assertEqual([c.args for c in capture.key.call_args_list],
                         [("clean", True, 42), ("clean", False, 42)])
