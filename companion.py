"""Mochi, TalkBot's floating Windows companion."""
import ctypes
import math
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

BG, PANEL, INK = "#212139", "#323250", "#25243c"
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
        root.title("TalkBot • Mochi")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-transparentcolor", KEY)
        root.configure(bg=KEY)
        self.c = tk.Canvas(root, bg=KEY, highlightthickness=0)
        self.c.pack(fill="both", expand=True)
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
            self.root.title("TalkBot - " + self.state)

    def action(self,x,y):
        if self.small:
            return None
        if y < 40 and x > 243:
            return "close" if x > 280 else "shrink"
        if 15 < x < W-15 and 208 <= y < 274:
            return "clean" if x < W/2 else "prompt"
        if 295 <= y <= 326:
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
        self.c.create_polygon(x+r,y,x+w-r,y,x+w,y,x+w,y+r,x+w,y+h-r,x+w,y+h,
                              x+w-r,y+h,x+r,y+h,x,y+h,x,y+h-r,x,y+r,x,y,
                              smooth=True,splinesteps=18,fill=color)

    def label(self,x,y,text,size=12,color=WHITE,bold=False,anchor="center"):
        self.c.create_text(x,y,text=text,fill=color,anchor=anchor,
                           font=("Segoe UI",-size,"bold" if bold else "normal"))

    def cat(self,x,y,t,scale):
        live = self.state == "listen"
        busy = self.state in ("load","work")
        y += math.sin(t*(6 if live else 2.5))*2
        ear = (6 + self.level*6) if live else 0
        def points(coords):
            return [v*scale+(x if i%2==0 else y) for i,v in enumerate(coords)]
        def oval(cx,cy,w,h,color):
            self.c.create_oval(*points((cx-w,cy-h,cx+w,cy+h)),fill=color,outline="")
        def line(coords,color,width):
            self.c.create_line(*points(coords),smooth=True,capstyle="round",fill=color,width=max(1,width*scale))
        def blob(coords,color):
            self.c.create_polygon(*points(coords),smooth=True,splinesteps=24,fill=color)
        accent = PINK if live else LILAC if busy else MINT
        oval(0,39,43,6,"#16162b")
        line((-49,3,-46,-51,0,-54,46,-51,49,3),accent,7)
        for d in (-1,1):
            for inset,col in ((0,WHITE),(7,PINK)):
                blob((d*(46-inset),-4,d*(43-inset),-54-ear+inset,
                      d*(34-inset/2),-52-ear+inset,d*(5+inset),-18,d*22,-6),col)
        oval(0,3,51,38,WHITE)
        oval(0,15,52,25,WHITE)
        for d in (-1,1):
            oval(d*49,8,10,18,INK)
            oval(d*51,8,8,16,accent)
            oval(d*53,4,2,6,"#ffffff")
            oval(d*30,17,8,4,PINK)
            xx = d*19 + (math.sin(t*5)*5 if busy else 0)
            if t%4.1 < .14 or busy:
                line((xx-5,6,xx,3,xx+5,6),INK,3)
            else:
                oval(xx,5,6 if live else 5,9 if live else 7,INK)
                oval(xx-1,2,2,2,"white")
            if live:
                oval(d*40,26,11,10,"#f6dabf")
                oval(d*40,24,10,9,WHITE)
            for j in range(2):
                a=65+12*j
                if live:
                    h=4+self.level*13+3*math.sin(t*10+j)
                    line((d*a,7-h,d*a,7+h),accent,4)
        oval(0,12,3,2,"#bc726c")
        if live:
            oval(0,19,4,4+self.level*3,INK)
        else:
            line((-7,17,-4,22,0,17,4,22,7,17),INK,2)
        if not live:
            for a,b in ((-72,-15),(70,3),(58,-32)):
                r = 4+math.sin(t*3+a)*2
                blob((a-r,b,a,b-1,a,b-r*1.6,a+1,b,a+r,b,a,b+1,a,b+r*1.6,a-1,b),accent)

    def draw(self,t):
        self.c.delete("all")
        live = self.state=="listen"
        color = PINK if live or self.state=="error" else MINT if self.ready else LILAC
        if self.small:
            self.rect(0,0,110,119,27,BG)
            self.cat(55,49,t,.64)
            self.label(55,94,{"listen":"Listening", "load":"Loading", "work":"Writing",
                       "hint":"Check me", "error":"Help"}.get(self.state,"Ready"),13,color,True)
            return
        self.rect(0,0,W,H,27,BG)
        self.label(20,23,"TalkBot",16,WHITE,True,"w")
        self.label(88,24,"/  Mochi",12,MUTED,False,"w")
        self.label(262,20,"−",23,MUTED)
        self.label(294,21,"×",21,MUTED)
        self.cat(158,98,t,1)
        title = self.status
        if live:
            title = f"Listening · {self.status.title()}   {int(t-self.started):02d}s"
        self.label(158,163,title,19 if len(title)<21 else 14,color,True)
        note = "Release to finish" if live else "Hold a key or a button below"
        if self.state=="load":
            note = "First launch can take a few minutes"
        elif self.state=="work":
            note = "Keep your cursor in place"
        elif self.state=="error":
            note = "Close and restart TalkBot"
        self.label(158,187,note,12,MUTED)
        for i,(mode,accent) in enumerate((("clean",MINT),("prompt",LILAC))):
            x=16+146*i
            active = live and self.status==mode
            self.rect(x,208,138,65,15,accent if active else PANEL)
            self.label(x+69,228,"Clean" if not i else "Prompt",16,INK if active else accent,True)
            keys = "  /  ".join(self.bindings.get(mode,[])) or ("Mouse only" if self.ready else "…")
            self.label(x+69,252,keys,12,INK if active else WHITE)
        self.label(158,286,"Basic formatting" if self.basic else "Local speech  ·  English",11,MUTED)
        self.rect(17,304,30,17,9,MINT if self.startup else "#515174")
        self.c.create_oval(33 if self.startup else 20,307,44 if self.startup else 31,318,outline="",fill=INK if self.startup else WHITE)
        self.label(55,312,"Start at sign-in",12,WHITE,False,"w")
        self.label(257,312,"Copy last",13,MINT if self.last else "#9693af",True)
        self.label(158,337,"Drag to move  ·  − for mini mode",11,MUTED)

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
        self.root.after(45 if self.state=="listen" else 100,self.tick)


def main():
    import win32api, win32event
    root = tk.Tk()
    root.withdraw()
    mutex = win32event.CreateMutex(None, False, r"Local\TalkBotDictation")
    if win32api.GetLastError() == 183:
        messagebox.showinfo("TalkBot", "TalkBot is already open. Close Preview or the old version with Ctrl+Alt+F12 first.")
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
