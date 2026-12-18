"""Shiro, TalkBot's floating Windows companion."""
from PIL import ImageTk
import shiro
import os
from pathlib import Path
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox
import tomllib

import smart_voice_prompter as bot

BG, INK = shiro.NIGHT, "#201a36"
MINT, PINK, WHITE, MUTED = "#8fe9ce", "#ffb5af", "#fff6e9", "#c2bfdc"
LILAC, KEY = "#c8bbff", "#010203"
W, H = 316, 354



class Buddy:
    def __init__(self, root, cfg):
        self.root, self.cfg = root, cfg
        self.events = queue.SimpleQueue()
        self.capture = None
        self.state, self.status = "load", "Loading speech…"
        self.last, self.bindings = "", {}
        self.basic = self.small = self.ready = False
        self.started = time.monotonic()
        self.expire = 0
        self.pressed = self.drag = None
        self.level = 0
        self.start_link = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup/TalkBot Dictation.lnk"
        self.startup = self.start_link.exists()
        root.title("Shiro")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-transparentcolor", KEY)
        root.configure(bg=KEY)
        self.c = tk.Canvas(root, bg=KEY, highlightthickness=0)
        self.c.pack(fill="both", expand=True)
        self.gaze = 0.0
        self.changed = self.started
        self.portrait = None
        self.hover = None
        self.place(root.winfo_screenwidth()-W-28, root.winfo_screenheight()-H-90)
        self.c.bind("<ButtonPress-1>", self.press)
        self.c.bind("<B1-Motion>", self.move)
        self.c.bind("<ButtonRelease-1>", self.release)
        self.c.bind("<Motion>", lambda e: self.c.config(cursor="hand2" if self.action(e.x,e.y) else "fleur"))
        self.tick()
        root.update_idletasks()
        # Mouse controls must leave the editor and its caret active.
        import win32gui
        hwnd = win32gui.GetParent(root.winfo_id()) or root.winfo_id()
        win32gui.SetWindowLong(hwnd, -20, win32gui.GetWindowLong(hwnd, -20) | 0x08000000)

    def place(self, x, y):
        w, h = (110, 119) if self.small else (W,H)
        x = min(max(0,x), self.root.winfo_screenwidth()-w)
        y = min(max(0,y), self.root.winfo_screenheight()-h-54)
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def post(self, event, data):
        self.events.put((event, data))

    def receive(self, event, data):
        if event == "result":
            self.last = data
        elif event == "offline":
            self.basic = data
        else:
            self.changed = time.monotonic()
            self.state, self.status = event, data
            self.expire = 0
            if event == "ready":
                self.ready, self.bindings, self.status = True, data, "Ready"
            elif event == "listen":
                self.started = time.monotonic()
            elif event == "hint":
                self.expire = time.monotonic() + 4
            elif event == "error":
                self.ready = False
            self.root.title("Shiro - " + self.state)

    def action(self,x,y):
        if self.small:
            return None
        if y < 40 and x > 243:
            return "close" if x > 280 else "shrink"
        if 15 < x < W-15 and 224 <= y < 292:
            return "clean" if x < W/2 else "prompt"
        if 303 <= y <= 344:
            return "startup" if x < 182 else "copy"
        return None

    def press(self,e):
        a = self.action(e.x,e.y)
        if a == "close":
            bot.stop.set()
            self.root.destroy()
        elif a == "shrink":
            self.resize()
        elif a in bot.PROMPTS and self.ready:
            self.pressed = a
            self.capture.key(a, True, bot.focus())
        elif a == "copy" and self.last:
            import win32clipboard as cb
            try:
                with bot.clipboard(cb):
                    cb.EmptyClipboard()
                    cb.SetClipboardText(self.last, cb.CF_UNICODETEXT)
                self.flash("Copied · Paste with Ctrl+V")
            except Exception:
                self.flash("Clipboard busy · Try again")
        elif a == "startup":
            self.toggle_start()
        elif not a:
            self.drag = (e.x_root,e.y_root,self.root.winfo_x(),self.root.winfo_y())

    def flash(self,text):
        if self.ready and self.state in ("ready","hint"):
            self.receive("hint", text)

    def toggle_start(self):
        try:
            if self.startup:
                self.start_link.unlink(missing_ok=True)
            else:
                from win32com.client import Dispatch
                link = Dispatch("WScript.Shell").CreateShortcut(str(self.start_link))
                link.TargetPath = str(Path(sys.executable).with_name("pythonw.exe"))
                link.Arguments = '"' + str(Path(__file__).resolve()) + '"'
                link.WorkingDirectory = str(bot.CONFIG.parent)
                link.Save()
            self.startup = self.start_link.exists()
            self.flash("Sign-in launch " + ("on" if self.startup else "off"))
        except Exception:
            self.flash("Could not change startup")

    def move(self,e):
        if self.drag:
            x,y,a,b = self.drag
            self.place(a+e.x_root-x,b+e.y_root-y)

    def release(self,e):
        if self.pressed:
            self.capture.key(self.pressed, False, bot.focus())
            self.pressed = None
        if self.small and self.drag and abs(e.x_root-self.drag[0])+abs(e.y_root-self.drag[1]) < 5:
            self.resize()
        self.drag = None

    def resize(self):
        self.small = not self.small
        sign = 1 if self.small else -1
        self.place(self.root.winfo_x()+sign*(W-110), self.root.winfo_y()+sign*(H-119))

    def rect(self,x,y,w,h,r,color):
        self.c.create_polygon(
            x+r,y, x+w-r,y, x+w,y, x+w,y+r, x+w,y+h-r, x+w,y+h,
            x+w-r,y+h, x+r,y+h, x,y+h, x,y+h-r, x,y+r, x,y,
            smooth=True, splinesteps=24, fill=color, outline="")

    def label(self,x,y,text,size=12,color=WHITE,bold=False,anchor="center"):
        self.c.create_text(x,y,text=text,fill=color,anchor=anchor,
                           font=("Segoe UI",-size,"bold" if bold else "normal"))

    def draw(self, t):
        self.c.delete("all")
        x = self.c.winfo_pointerx() - self.root.winfo_rootx()
        y = self.c.winfo_pointery() - self.root.winfo_rooty()
        self.hover = self.action(x, y)
        center = 55 if self.small else W/2
        self.gaze += .18 * (max(-1, min(1, (x-center)/220)) - self.gaze)
        mood = shiro.expression(self.state, self.status, t-self.changed, time.localtime().tm_hour)
        self.portrait = ImageTk.PhotoImage(shiro.render(t, mood, self.level, self.gaze, self.small),
                                           master=self.root)
        live = self.state == "listen"
        accent = PINK if mood == "worried" else MINT if self.ready else LILAC
        if self.small:
            self.rect(0, 0, 110, 119, 24, BG)
            self.c.create_image(55, 49, image=self.portrait)
            self.label(55, 104, {"listen":"Listening", "load":"Loading", "work":"Thinking",
                       "hint":"Done" if mood=="joy" else "Check me", "error":"Help"}.get(self.state,"Ready"),
                       13, accent, True)
            return

        self.rect(0, 0, W, H, 40, BG)
        self.c.create_image(158, 89, image=self.portrait)
        self.c.create_line(0, 178, W, 178, fill=BG)
        self.label(17, 21, "Shiro", 18, WHITE, True, "w")
        for action, cx in (("shrink",262), ("close",294)):
            self.c.create_oval(cx-12,9,cx+12,33,fill="#484363" if self.hover==action else "#302d4a",outline="")
        self.label(262, 20, "−", 18, WHITE)
        self.label(294, 20, "×", 17, WHITE)
        title = self.status
        note = "Hold a button or shortcut to speak"
        if live:
            title = f"Listening · {self.status.title()}   {int(t-self.started):02d}s"
            note = "Release to finish"
        elif self.state=="load":
            note = "First launch can take a few minutes"
        elif self.state=="work":
            note = "Keep your cursor in place"
        elif self.state=="error":
            note = "Close and restart Shiro"
        elif self.basic:
            note = "Basic formatting · Hold to speak"
        self.label(158, 181, title, 20 if len(title)<22 else 15, accent, True)
        self.label(158, 205, note, 13, MUTED)
        for i, (mode, color) in enumerate((("clean", MINT), ("prompt", LILAC))):
            left = 14 + 148*i
            active = live and self.status == mode
            fill = color if active else ("#233b40", "#382f54")[i]
            text = INK if active else color
            self.rect(left, 224, 140, 68, 29, color if self.hover==mode else fill)
            self.rect(left+1, 225, 138, 66, 28, fill)
            self.label(left+70, 245, mode.title(), 17, text, True)
            keys = "  /  ".join(self.bindings.get(mode, [])) or ("Mouse only" if self.ready else "…")
            self.label(left+70, 270, keys, 12, INK if active else WHITE)
        self.rect(16, 314, 30, 17, 10, MINT if self.startup else "#514d70")
        knob = 37 if self.startup else 25
        self.c.create_oval(knob-6,316,knob+6,328,outline="",fill=INK if self.startup else WHITE)
        self.label(54, 322, "Start at sign-in", 13, WHITE, False, "w")
        copy_color = MINT if self.last else "#9693af"
        for dx, dy in ((0,0),(4,4)):
            self.c.create_rectangle(222+dx,314+dy,231+dx,325+dy,outline=copy_color,fill=BG)
        self.label(244, 322, "Copy last", 12, copy_color, True, "w")

    def tick(self):
        while not self.events.empty():
            self.receive(*self.events.get())
        if bot.stop.is_set() and self.ready:
            self.root.destroy()
            return
        now=time.monotonic()
        if self.expire and now>self.expire:
            self.receive("ready",self.bindings)
        self.level = max(self.level*.72, self.capture.level if self.capture else 0)
        self.draw(now)
        self.root.after(40 if self.state=="listen" else 60,self.tick)


def main():
    import win32api, win32event
    root = tk.Tk()
    root.withdraw()
    mutex = win32event.CreateMutex(None, False, r"Local\TalkBotDictation")
    if win32api.GetLastError() == 183:
        messagebox.showinfo("Shiro", "Shiro or Preview is already open. Press Ctrl+Alt+F12 to close it first.")
        return
    cfg = tomllib.loads(bot.CONFIG.read_text(encoding="utf-8-sig"))
    view = Buddy(root, cfg)
    root.deiconify()
    def worker():
        try:
            model = bot.load_asr(cfg["speech"])
            bot.run(cfg, model, False, view)
        except Exception as exc:
            message = {"PortAudioError": "Check microphone", "LocalEntryNotFoundError": "Run Setup.cmd first",
                       "RuntimeError": "Check devices and hotkeys"}.get(type(exc).__name__, type(exc).__name__)
            view.post("error", message)
    threading.Thread(target=worker,daemon=True).start()
    root.mainloop()


if __name__ == "__main__":
    if sys.stdout is None:
        sys.stdout = sys.stderr = open(os.devnull,"w",encoding="utf8")
    main()
