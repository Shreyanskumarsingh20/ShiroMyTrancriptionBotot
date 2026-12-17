import unittest
import json
from unittest.mock import patch
import companion as ui
import prompting


class PromptTests(unittest.TestCase):
    def test_spoken_constraints(self):
        body = "I want you to build a login page using React and make sure it has dark mode and email validation."
        output = prompting.unpack(json.dumps({"task": "Build a login page using React.", "requirements":["Add a social network."]}), body)
        self.assertEqual(prompting.format_prompt(output),
                         "Task\nBuild a login page using React.\n\nRequirements\n- Make sure it has dark mode and email validation.")

    def test_model_offline(self):
        with patch.object(ui.bot, "chat", side_effect=TimeoutError):
            text, submit = ui.bot.refine("Plan a trip with a budget of 500 rupees send prompt", "prompt",
                                          {"controls":{"auto_enter": True}, "rewrite":{}})
        self.assertIn("Requirements\n- Budget: 500 rupees", text)
        self.assertFalse(submit)

    def test_guard_negations(self):
        self.assertFalse(prompting.faithful("Do not write tests", "Write tests"))


class CompanionTests(unittest.TestCase):
    def test_mouse_recording_target(self):
        root = ui.tk.Tk()
        root.withdraw()
        try:
            buddy = ui.Buddy(root,{})
            root.deiconify()
            root.update()
            buddy.capture = ui.bot.Capture(10, buddy.post)
            buddy.receive("ready", {"prompt":["F9"]})
            with patch.object(ui.bot,"focus",return_value=(123,456)):
                buddy.c.event_generate("<ButtonPress-1>",x=213,y=235)
                self.assertEqual(buddy.capture.active, "prompt")
                buddy.capture.audio([1],1,None,False)
                buddy.c.event_generate("<ButtonRelease-1>",x=213,y=235)
            self.assertEqual(buddy.capture.jobs.get_nowait()[:3], ("prompt",[[1]],(123,456)))
            buddy.resize()
            root.update()
            self.assertEqual(root.winfo_width(), 110)
            buddy.resize()
            buddy.receive("listen","clean")
            buddy.draw(10)
        finally:
            root.destroy()
