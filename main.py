"""Fisch Screen Assistant: live, user-controlled screen monitor."""
from __future__ import annotations
import queue, threading, tkinter as tk
from tkinter import ttk, messagebox, filedialog
try:
    import keyboard
except ImportError:
    keyboard = None
try:
    import mss
    from PIL import Image, ImageTk, ImageChops, ImageStat
except ImportError:
    mss = Image = ImageTk = ImageChops = ImageStat = None

BG, PANEL, PANEL2 = "#101319", "#191f29", "#222b38"
TEXT, MUTED, GREEN, RED, PURPLE, YELLOW = "#edf2f7", "#9ba8b8", "#50d890", "#ff667d", "#9a86ff", "#f2c66d"

class FischAssistant:
    def __init__(self, root):
        self.root, self.running, self.closing = root, False, False
        self.stop_event, self.frames = threading.Event(), queue.Queue(maxsize=2)
        self.hotkey = self.worker = self.last_frame = self.photo = None
        root.title("Fisch Screen Assistant")
        root.geometry("760x620"); root.minsize(650, 540); root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.styles(); self.build(); self.register_hotkey(); self.check_deps()
        root.after(80, self.poll_frames)

    def styles(self):
        s=ttk.Style(); s.theme_use("clam")
        s.configure("TButton",font=("Segoe UI",9,"bold"),padding=(12,9),background=PANEL2,foreground=TEXT,borderwidth=0)
        s.map("TButton",background=[("active","#344155")])
        s.configure("TEntry",fieldbackground=PANEL2,foreground=TEXT,insertcolor=TEXT,padding=7)
        s.configure("TLabel",background=BG,foreground=TEXT,font=("Segoe UI",9))

    def build(self):
        h=tk.Frame(self.root,bg=BG); h.pack(fill="x",padx=22,pady=(18,12))
        tk.Label(h,text="FISCH SCREEN ASSISTANT",bg=BG,fg=TEXT,font=("Segoe UI",18,"bold")).pack(anchor="w")
        tk.Label(h,text="Live screen monitor · manual control stays with you",bg=BG,fg=MUTED).pack(anchor="w",pady=(3,0))
        p=tk.Frame(self.root,bg=PANEL,padx=14,pady=12); p.pack(fill="x",padx=22,pady=(0,12))
        tk.Label(p,text="CAPTURE REGION",bg=PANEL,fg=PURPLE,font=("Segoe UI",9,"bold")).grid(row=0,column=0,columnspan=8,sticky="w",pady=(0,8))
        self.fields={}
        for col,(key,label,default) in enumerate([("monitor","Monitor","1"),("left","X","0"),("top","Y","0"),("width","Width","800"),("height","Height","450")]):
            tk.Label(p,text=label,bg=PANEL,fg=MUTED,font=("Segoe UI",8)).grid(row=1,column=col,sticky="w",padx=(0,8))
            v=tk.StringVar(value=default); self.fields[key]=v
            ttk.Entry(p,textvariable=v,width=9).grid(row=2,column=col,sticky="ew",padx=(0,8))
        ttk.Button(p,text="FULL MONITOR",command=self.fill_monitor).grid(row=2,column=5,padx=(2,0))
        ttk.Button(p,text="SAVE FRAME",command=self.save_frame).grid(row=2,column=6,padx=(8,0))
        box=tk.Frame(self.root,bg=PANEL,padx=12,pady=12); box.pack(fill="both",expand=True,padx=22,pady=(0,12))
        bar=tk.Frame(box,bg=PANEL); bar.pack(fill="x",pady=(0,8))
        tk.Label(bar,text="LIVE PREVIEW",bg=PANEL,fg=TEXT,font=("Segoe UI",9,"bold")).pack(side="left")
        self.activity=tk.Label(bar,text="IDLE",bg=PANEL,fg=YELLOW,font=("Segoe UI",9,"bold")); self.activity.pack(side="right")
        self.preview=tk.Label(box,text="Press START MONITOR to view the selected region",bg="#0b0e13",fg=MUTED,font=("Segoe UI",10))
        self.preview.pack(fill="both",expand=True)
        f=tk.Frame(self.root,bg=BG); f.pack(fill="x",padx=22,pady=(0,12))
        self.button=ttk.Button(f,text="START MONITOR",command=self.toggle); self.button.pack(side="left")
        self.motion=tk.Label(f,text="Visual change: —",bg=BG,fg=MUTED); self.motion.pack(side="left",padx=14)
        tk.Label(f,text="F6  EMERGENCY STOP",bg=BG,fg=PURPLE,font=("Segoe UI",9,"bold")).pack(side="right")
        self.status=tk.Label(self.root,text="Ready · no game inputs are sent",bg=BG,fg=MUTED,font=("Segoe UI",8))
        self.status.pack(anchor="w",padx=24,pady=(0,12))

    def check_deps(self):
        if mss is None or Image is None:
            self.status.configure(text="Missing screen-capture packages · run: py -m pip install -r requirements.txt")
    def register_hotkey(self):
        if keyboard:
            try: self.hotkey=keyboard.add_hotkey("F6",lambda:self.root.after(0,self.stop))
            except Exception: self.status.configure(text="F6 unavailable · use the on-screen STOP button")

    def fill_monitor(self):
        if mss is None: return
        try:
            with mss.mss() as s:
                i=int(self.fields["monitor"].get()); mon=s.monitors[i]
            for k in ("left","top","width","height"): self.fields[k].set(str(mon[k]))
            self.status.configure(text=f"Region set to monitor {i}. Press START MONITOR.")
        except Exception as e: messagebox.showerror("Monitor selection",str(e))

    def settings(self):
        try: v={k:int(x.get()) for k,x in self.fields.items()}
        except ValueError: raise ValueError("Region values must be whole numbers.")
        if v["monitor"]<1 or v["left"]<0 or v["top"]<0 or v["width"]<80 or v["height"]<60:
            raise ValueError("Monitor must be >=1, X/Y >=0, and region at least 80×60.")
        return v

    def toggle(self): self.stop() if self.running else self.start()
    def start(self):
        if mss is None or Image is None:
            messagebox.showerror("Dependencies missing","Run: py -m pip install -r requirements.txt"); return
        try:
            v=self.settings()
            with mss.mss() as s:
                if v["monitor"]>=len(s.monitors): raise ValueError("That monitor number is unavailable.")
                bounds=s.monitors[v["monitor"]]
            if v["left"]+v["width"]>bounds["left"]+bounds["width"] or v["top"]+v["height"]>bounds["top"]+bounds["height"]:
                raise ValueError("The region extends beyond the selected monitor.")
        except Exception as e: messagebox.showerror("Invalid capture region",str(e)); return
        self.region={k:v[k] for k in ("left","top","width","height")}
        self.stop_event.clear(); self.running=True; self.button.configure(text="STOP MONITOR")
        self.status.configure(text="Monitoring selected region · F6 or STOP pauses capture")
        self.worker=threading.Thread(target=self.capture_loop,daemon=True); self.worker.start()

    def capture_loop(self):
        previous=None
        try:
            with mss.mss() as s:
                while not self.stop_event.is_set():
                    raw=s.grab(self.region)
                    frame=Image.frombytes("RGB",raw.size,raw.rgb)
                    tiny=frame.resize((160,90)).convert("L"); change=0.0
                    if previous is not None: change=ImageStat.Stat(ImageChops.difference(tiny,previous)).mean[0]
                    previous=tiny
                    try: self.frames.put_nowait((frame,change))
                    except queue.Full:
                        try: self.frames.get_nowait()
                        except queue.Empty: pass
                        self.frames.put_nowait((frame,change))
                    self.stop_event.wait(.12)
        except Exception as e: self.root.after(0,lambda msg=str(e):self.capture_failed(msg))

    def capture_failed(self,msg):
        self.stop(); self.status.configure(text="Capture error: "+msg)
    def poll_frames(self):
        newest=None
        try:
            while True: newest=self.frames.get_nowait()
        except queue.Empty: pass
        if newest and self.running:
            frame,change=newest; self.last_frame=frame
            frame=frame.copy(); frame.thumbnail((max(320,self.preview.winfo_width()-12),max(180,self.preview.winfo_height()-12)))
            self.photo=ImageTk.PhotoImage(frame); self.preview.configure(image=self.photo,text="")
            self.motion.configure(text=f"Visual change: {change:.1f}/255")
            self.activity.configure(text="SCREEN ACTIVE" if change>8 else "MOSTLY STILL",fg=GREEN if change>8 else YELLOW)
        self.root.after(80,self.poll_frames)

    def save_frame(self):
        if self.last_frame is None: messagebox.showinfo("No frame yet","Start the monitor before saving a frame."); return
        path=filedialog.asksaveasfilename(defaultextension=".png",filetypes=[("PNG image","*.png")],initialfile="fisch-screen.png")
        if path:
            self.last_frame.save(path); self.status.configure(text="Frame saved: "+path)

    def stop(self):
        if not self.running: return
        self.running=False; self.stop_event.set(); self.button.configure(text="START MONITOR")
        self.activity.configure(text="PAUSED",fg=RED); self.status.configure(text="Stopped · manual control is yours")

    def close(self):
        if self.closing: return
        self.closing=True; self.stop()
        if keyboard and self.hotkey:
            try: keyboard.remove_hotkey(self.hotkey)
            except Exception: pass
        self.root.destroy()

def main():
    root=tk.Tk(); FischAssistant(root); root.mainloop()
if __name__=="__main__": main()
