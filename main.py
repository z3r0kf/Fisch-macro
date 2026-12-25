"""Fisch Macro - desktop control panel.

This first milestone implements the control surface and emergency stop.
It deliberately does not automate gameplay or attempt to avoid anti-cheat systems.
"""
from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk

try:
    import keyboard
except ImportError:
    keyboard = None


BG = "#111318"
PANEL = "#1a1d25"
PANEL_ALT = "#222633"
TEXT = "#f2f3f7"
MUTED = "#9ba3b4"
PURPLE = "#9b7bff"
GREEN = "#54d69a"
RED = "#ff647c"


class FischMacroApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.enabled = False
        self.closing = False
        self.hotkey_handle = None

        root.title("Fisch Macro")
        root.geometry("440x340")
        root.minsize(400, 320)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)

        self._configure_styles()
        self._build_ui()
        self._register_hotkey()

    def _configure_styles(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(14, 10),
            background=PANEL_ALT,
            foreground=TEXT,
            borderwidth=0,
        )
        style.map("TButton", background=[("active", "#303648")])
        style.configure(
            "Status.TLabel",
            background=PANEL,
            foreground=MUTED,
            font=("Segoe UI", 10),
        )

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=24, pady=(22, 14))

        tk.Label(
            header, text="FISCH MACRO", bg=BG, fg=TEXT,
            font=("Segoe UI", 18, "bold")
        ).pack(anchor="w")
        tk.Label(
            header, text="Fishing assistant control panel",
            bg=BG, fg=MUTED, font=("Segoe UI", 9)
        ).pack(anchor="w", pady=(3, 0))

        panel = tk.Frame(self.root, bg=PANEL, highlightthickness=1,
                         highlightbackground="#292e3b")
        panel.pack(fill="both", expand=True, padx=24, pady=4)

        self.state_label = tk.Label(
            panel, text="OFF", bg=PANEL, fg=RED,
            font=("Segoe UI", 26, "bold")
        )
        self.state_label.pack(pady=(22, 4))

        self.detail_label = tk.Label(
            panel, text="Automation is stopped.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9)
        )
        self.detail_label.pack()

        self.toggle_button = ttk.Button(
            panel, text="START", command=self.toggle
        )
        self.toggle_button.pack(fill="x", padx=28, pady=(20, 10))

        self.status_label = ttk.Label(
            panel, text="Control panel ready · gameplay engine not connected",
            style="Status.TLabel", wraplength=340, justify="center"
        )
        self.status_label.pack(padx=20, pady=(4, 14))

        footer = tk.Frame(self.root, bg=BG)
        footer.pack(fill="x", padx=24, pady=(12, 18))
        tk.Label(
            footer, text="F6  ·  EMERGENCY STOP",
            bg=BG, fg=PURPLE, font=("Segoe UI", 9, "bold")
        ).pack(side="left")
        tk.Label(
            footer, text="Manual control always takes priority",
            bg=BG, fg=MUTED, font=("Segoe UI", 8)
        ).pack(side="right")

    def _register_hotkey(self) -> None:
        if keyboard is None:
            self.status_label.configure(
                text="Install requirements to enable the global F6 hotkey."
            )
            return
        try:
            self.hotkey_handle = keyboard.add_hotkey(
                "F6", lambda: self.root.after(0, self.stop),
                suppress=False
            )
        except Exception as exc:
            self.status_label.configure(
                text=f"Global hotkey unavailable: {exc}. Use the STOP button."
            )

    def toggle(self) -> None:
        if self.enabled:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        # The gameplay automation engine will be connected in a later milestone.
        self.enabled = True
        self.state_label.configure(text="ON", fg=GREEN)
        self.detail_label.configure(text="Armed · waiting for the fishing engine")
        self.toggle_button.configure(text="STOP")
        self.status_label.configure(
            text="Control panel is ON. No game inputs are being sent yet."
        )

    def stop(self) -> None:
        self.enabled = False
        self.state_label.configure(text="OFF", fg=RED)
        self.detail_label.configure(text="Automation is stopped.")
        self.toggle_button.configure(text="START")
        self.status_label.configure(text="Stopped · manual control is yours.")

    def close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.stop()
        if keyboard is not None and self.hotkey_handle is not None:
            try:
                keyboard.remove_hotkey(self.hotkey_handle)
            except Exception:
                pass
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    FischMacroApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
