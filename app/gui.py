"""SnipKeys window — Transformaiton Warm Cream brand, ALO up top.

Layout (Royal's v2 spec):
  header   ALO avatar (click = chat) · title · ⚙ settings (top-right)
  toggle   one big graphical ON/OFF switch (pause/resume everything)
  profile  switcher + Edit + big "👤 Fill this page" button
  list     rows: ✔ checkmark toggles on/off · double-click edits · × deletes
  bottom   one round + button to add a shortcut
  footer   transformaiton.net | UPDATE TO LATEST | HELP
"""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__, alo as alo_brain, autostart, clipboard_win, update
from .clipboard_html import html_to_plain_text
from .engine import Engine
from .fill_server import FillServer, format_fill_report, generate_token
from .profiles import (FIELD_LABELS, PROFILE_FIELDS, Profile, ProfileStore,
                       describe_missing)
from .snippets import (CONTENT_HTML, CONTENT_TEXT, TRIGGER_ABBREV,
                       TRIGGER_HOTKEY, Snippet)
from .storage import Store, export_backup, import_backup
from .triggers import validate_abbreviation, validate_hotkey

IS_WINDOWS = sys.platform.startswith("win")
ASSETS = Path(__file__).resolve().parent.parent / "assets"
EXTENSION_DIR = Path(__file__).resolve().parent.parent / "extension"

# Transformaiton "Warm Cream" brand
CREAM = "#FFF6EA"
INK = "#1E1B3A"
INK_SOFT = "#4A4665"
CORAL = "#FF5A36"
CYAN = "#8FE3F2"
BLUE = "#2F6BF0"
YELLOW = "#FFD23F"
PEACH = "#FFE3D6"
CARD = "#FFFFFF"
DIVIDER = "#D9CDBB"
GREEN = "#1F9D55"
FONT = "Segoe UI"


def load_image(name: str, width: int):
    """Brand PNG -> Tk image at the requested width (None if missing)."""
    path = ASSETS / name
    if not path.exists():
        return None
    try:
        from PIL import Image, ImageTk
        img = Image.open(path).convert("RGBA")
        height = max(1, round(img.height * width / img.width))
        return ImageTk.PhotoImage(img.resize((width, height), Image.LANCZOS))
    except Exception:
        try:
            img = tk.PhotoImage(file=str(path))
            factor = max(1, img.width() // width)
            return img.subsample(factor, factor)
        except tk.TclError:
            return None


class SnipKeysApp:
    def __init__(self, root: tk.Tk, store: Store, profile_store: ProfileStore):
        self.root = root
        self.store = store
        self.profiles = profile_store
        self._queue: queue.Queue = queue.Queue()
        self._editor_open = False
        self._dialog_open = False
        self._tray = None
        self._quitting = False
        self._images: list = []          # keep PhotoImage refs alive
        self._alo_visible = False
        self._fill_pending_id: str | None = None

        root.title(f"TNet SnipKeys v{__version__}")
        root.geometry("420x680")
        root.minsize(380, 560)
        root.configure(bg=CREAM)
        root.attributes("-topmost", bool(store.settings.get("always_on_top", True)))
        self._set_window_icon()

        self.engine = Engine(
            store, is_suppressed=self._is_suppressed,
            on_status=lambda m: self._queue.put(("status", m)),
            profile_provider=lambda: self.profiles.active)
        self.server = self._make_server()

        self._build_ui()
        self._refresh_list()
        self._refresh_profile_card()
        self._draw_toggle()
        self._alo_say(self._alo_greeting())

        root.protocol("WM_DELETE_WINDOW", self.hide)
        root.bind("<Unmap>", self._on_unmap)
        self.root.after(120, self._poll_queue)

        started = self.engine.start(
            show_hide_hotkey=store.settings.get("show_hide_hotkey", "ctrl+alt+s"),
            on_show_hide=lambda: self._queue.put(("toggle", None)))
        if started:
            self._set_status("Listening… type a shortcut anywhere, or press its hotkey.")
        self._start_tray()

    # ------------------------------------------------------------- server
    def _make_server(self) -> FillServer:
        token = str(self.store.settings.get("pairing_token") or "")
        if not token:
            token = generate_token()
            self.store.settings["pairing_token"] = token
            self.store.save()
        server = FillServer(
            token=token,
            port=int(self.store.settings.get("server_port") or 47821),
            profile_provider=lambda: (
                self.profiles.active.values(),
                bool(self.store.settings.get("overwrite_filled", False))),
            on_result=lambda payload: self._queue.put(("fill_result", payload)))
        if not server.start():
            self._queue.put(("status", server.error))
        return server

    def _alo_greeting(self) -> str:
        profile = self.profiles.active
        missing = profile.missing()
        if missing:
            return (f"Hi! I'm ALO 🤖 Your “{profile.name}” profile still needs: "
                    f"{describe_missing(missing)}. Tell me here — like "
                    "“my linkedin is …” — or tap 👤 Edit profile. Then "
                    "“fill this page” does the typing for you.")
        return (f"Hi! I'm ALO 🤖 Your “{profile.name}” profile is ready. "
                "Open any form and say “fill this page”, or type “help”.")

    # ------------------------------------------------------------------ UI
    def _set_window_icon(self):
        ico = ASSETS / "icon.ico"
        if IS_WINDOWS and ico.exists():
            try:
                self.root.iconbitmap(str(ico))
            except tk.TclError:
                pass

    def _img(self, name: str, width: int):
        img = load_image(name, width)
        if img is not None:
            self._images.append(img)
        return img

    def _build_ui(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TButton", font=(FONT, 9), padding=(8, 4))
        style.configure("Accent.TButton", background=BLUE, foreground="white",
                        font=(FONT, 10, "bold"), padding=(10, 6))
        style.map("Accent.TButton", background=[("active", "#2456c4")])
        style.configure("Coral.TButton", background=CORAL, foreground=INK,
                        font=(FONT, 11, "bold"), padding=(10, 8))
        style.map("Coral.TButton", background=[("active", "#ff7355")])
        style.configure("TCombobox", font=(FONT, 9))

        # ---- header: ALO + title + gear ---------------------------------
        header = tk.Frame(self.root, bg=INK)
        header.pack(fill="x")
        alo_img = self._img("alo-hello.png", 54)
        alo_btn = tk.Button(header, image=alo_img, text="🤖" if not alo_img else "",
                            bg=INK, activebackground=INK, bd=0, cursor="hand2",
                            command=self.toggle_alo)
        alo_btn.pack(side="left", padx=(8, 2), pady=4)
        title_box = tk.Frame(header, bg=INK)
        title_box.pack(side="left", pady=6)
        tk.Label(title_box, text="TNet SnipKeys", bg=INK, fg="white",
                 font=(FONT, 15, "bold")).pack(anchor="w")
        tk.Label(title_box, text="Type it. Paste it. Fill it. — tap ALO to chat",
                 bg=INK, fg=CYAN, font=(FONT, 8)).pack(anchor="w")
        tk.Button(header, text="⚙", bg=INK, fg="white", bd=0, cursor="hand2",
                  font=(FONT, 16), activebackground=INK, activeforeground=YELLOW,
                  command=self.open_settings).pack(side="right", padx=10)

        # ---- middle: main view / ALO view stacked -----------------------
        self.middle = tk.Frame(self.root, bg=CREAM)
        self.middle.pack(fill="both", expand=True)
        self.main_view = tk.Frame(self.middle, bg=CREAM)
        self.alo_view = tk.Frame(self.middle, bg=CREAM)
        for view in (self.main_view, self.alo_view):
            view.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.main_view.lift()
        self._build_main_view()
        self._build_alo_view()

        # ---- status + footer ---------------------------------------------
        self.status = tk.Label(self.root, bg=PEACH, fg=INK, anchor="w",
                               font=(FONT, 8), wraplength=400, justify="left")
        self.status.pack(fill="x", ipady=4)
        footer = tk.Frame(self.root, bg=INK)
        footer.pack(fill="x", side="bottom")
        site = tk.Label(footer, text="transformaiton.net", bg=INK, fg=CYAN,
                        font=(FONT, 9, "underline"), cursor="hand2")
        site.pack(side="left", padx=10, pady=7)
        site.bind("<Button-1>", lambda e: webbrowser.open(update.SITE_URL))
        tk.Button(footer, text="UPDATE TO LATEST", bg=INK, fg="white", bd=0,
                  cursor="hand2", font=(FONT, 9, "bold"), activebackground=INK,
                  activeforeground=YELLOW,
                  command=self.check_update).pack(side="left", expand=True)
        tk.Button(footer, text="HELP", bg=INK, fg="white", bd=0, cursor="hand2",
                  font=(FONT, 9, "bold"), activebackground=INK,
                  activeforeground=YELLOW,
                  command=lambda: webbrowser.open(update.HELP_URL)
                  ).pack(side="right", padx=10)

    def _build_main_view(self):
        view = self.main_view
        # ---- big ON/OFF toggle -------------------------------------------
        toggle_row = tk.Frame(view, bg=CREAM)
        toggle_row.pack(fill="x", padx=12, pady=(8, 2))
        self.toggle_canvas = tk.Canvas(toggle_row, width=68, height=34, bg=CREAM,
                                       highlightthickness=0, cursor="hand2")
        self.toggle_canvas.pack(side="left")
        self.toggle_canvas.bind("<Button-1>", lambda e: self.toggle_pause())
        self.toggle_label = tk.Label(toggle_row, bg=CREAM, fg=INK,
                                     font=(FONT, 11, "bold"))
        self.toggle_label.pack(side="left", padx=8)
        tk.Label(toggle_row, text="Ctrl+Alt+S = show/hide", bg=CREAM,
                 fg=INK_SOFT, font=(FONT, 8)).pack(side="right")

        # ---- profile card --------------------------------------------------
        card = tk.Frame(view, bg=CARD, highlightbackground=DIVIDER,
                        highlightthickness=1)
        card.pack(fill="x", padx=12, pady=6)
        prow = tk.Frame(card, bg=CARD)
        prow.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(prow, text="👤 Profile", bg=CARD, fg=INK,
                 font=(FONT, 10, "bold")).pack(side="left")
        self.profile_combo = ttk.Combobox(prow, state="readonly", width=16)
        self.profile_combo.pack(side="left", padx=8)
        self.profile_combo.bind("<<ComboboxSelected>>", self._on_profile_pick)
        ttk.Button(prow, text="Edit", command=self.open_profile_editor
                   ).pack(side="right")
        self.profile_info = tk.Label(card, bg=CARD, fg=INK_SOFT, font=(FONT, 8),
                                     anchor="w", wraplength=380, justify="left")
        self.profile_info.pack(fill="x", padx=10)
        ttk.Button(card, text="👤  Fill this page", style="Coral.TButton",
                   command=self.fill_this_page).pack(fill="x", padx=10, pady=(4, 10))

        tk.Label(view, text="Your shortcuts — click ✔ on/off · double-click to edit",
                 bg=CREAM, fg=INK_SOFT, font=(FONT, 8)).pack(anchor="w", padx=12)

        # ---- snippet rows (scrollable) ------------------------------------
        list_wrap = tk.Frame(view, bg=CREAM)
        list_wrap.pack(fill="both", expand=True, padx=12, pady=(2, 0))
        self.list_canvas = tk.Canvas(list_wrap, bg=CREAM, highlightthickness=0)
        scrollbar = ttk.Scrollbar(list_wrap, orient="vertical",
                                  command=self.list_canvas.yview)
        self.list_frame = tk.Frame(self.list_canvas, bg=CREAM)
        self.list_frame.bind(
            "<Configure>",
            lambda e: self.list_canvas.configure(
                scrollregion=self.list_canvas.bbox("all")))
        self._list_window = self.list_canvas.create_window(
            (0, 0), window=self.list_frame, anchor="nw")
        self.list_canvas.bind(
            "<Configure>",
            lambda e: self.list_canvas.itemconfigure(self._list_window,
                                                     width=e.width))
        self.list_canvas.configure(yscrollcommand=scrollbar.set)
        self.list_canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.list_canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # ---- round + button -------------------------------------------------
        plus = tk.Canvas(view, width=52, height=52, bg=CREAM,
                         highlightthickness=0, cursor="hand2")
        plus.pack(pady=(4, 8))
        plus.create_oval(3, 3, 49, 49, fill=CORAL, outline=INK, width=2)
        plus.create_text(26, 25, text="+", fill=INK, font=(FONT, 26, "bold"))
        plus.bind("<Button-1>", lambda e: self.open_editor(None))

    def _on_mousewheel(self, event):
        if not self._alo_visible and not self._dialog_open:
            self.list_canvas.yview_scroll(int(-event.delta / 120) or
                                          (-1 if event.delta > 0 else 1), "units")

    def _build_alo_view(self):
        view = self.alo_view
        top = tk.Frame(view, bg=CREAM)
        top.pack(fill="x", padx=12, pady=(8, 2))
        typing = self._img("alo-typing.png", 64)
        if typing:
            tk.Label(top, image=typing, bg=CREAM).pack(side="left")
        box = tk.Frame(top, bg=CREAM)
        box.pack(side="left", padx=8)
        tk.Label(box, text="ALO", bg=CREAM, fg=INK,
                 font=(FONT, 14, "bold")).pack(anchor="w")
        tk.Label(box, text="Your SnipKeys robot. Ask me to fill, fix or add.",
                 bg=CREAM, fg=INK_SOFT, font=(FONT, 8)).pack(anchor="w")
        ttk.Button(top, text="← Shortcuts", command=self.toggle_alo).pack(side="right")

        self.chat = tk.Text(view, wrap="word", font=(FONT, 10), bg=CARD,
                            fg=INK, bd=0, highlightbackground=DIVIDER,
                            highlightthickness=1, padx=10, pady=8,
                            state="disabled")
        self.chat.pack(fill="both", expand=True, padx=12, pady=6)
        self.chat.tag_configure("alo", background="#EAF2FF", foreground=INK,
                                spacing3=8, lmargin1=4, rmargin=40)
        self.chat.tag_configure("user", background=PEACH, foreground=INK,
                                spacing3=8, lmargin1=40, rmargin=4,
                                justify="right")
        self.chat.tag_configure("who", font=(FONT, 8, "bold"), foreground=BLUE)

        row = tk.Frame(view, bg=CREAM)
        row.pack(fill="x", padx=12, pady=(0, 10))
        self.chat_entry = ttk.Entry(row, font=(FONT, 10))
        self.chat_entry.pack(side="left", fill="x", expand=True)
        self.chat_entry.bind("<Return>", lambda e: self._alo_send())
        ttk.Button(row, text="Send", style="Accent.TButton",
                   command=self._alo_send).pack(side="right", padx=(6, 0))
        chips = tk.Frame(view, bg=CREAM)
        chips.pack(fill="x", padx=12, pady=(0, 8))
        for label in ("fill this page", "what's missing?", "list shortcuts", "help"):
            ttk.Button(chips, text=label,
                       command=lambda t=label: self._alo_handle(t)
                       ).pack(side="left", padx=2)

    # ------------------------------------------------------------- helpers
    def _set_status(self, msg: str):
        self.status.configure(text="  " + msg)

    def _is_suppressed(self) -> bool:
        """True while our own window/editor has focus (don't expand while editing)."""
        if self._editor_open or self._dialog_open:
            return True
        try:
            return self.root.focus_displayof() is not None
        except tk.TclError:
            return False

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self._queue.get_nowait()
                if kind == "status":
                    self._set_status(payload)
                elif kind == "toggle":
                    self.toggle_visible()
                elif kind == "show":
                    self.show()
                elif kind == "pause":
                    self.toggle_pause()
                elif kind == "fill":
                    self.fill_this_page()
                elif kind == "alo":
                    self.show()
                    if not self._alo_visible:
                        self.toggle_alo()
                elif kind == "fill_result":
                    self._on_fill_result(payload)
                elif kind == "update_result":
                    self._on_update_result(payload)
                elif kind == "alo_reply":
                    self._alo_say(payload)
                elif kind == "quit":
                    self.quit()
        except queue.Empty:
            pass
        if not self._quitting:
            self.root.after(120, self._poll_queue)

    def _persist(self):
        self.store.save()
        self.engine.refresh()
        self._refresh_list()

    # ------------------------------------------------------------- toggle
    def _draw_toggle(self):
        """Graphical switch: green ON = listening, grey OFF = paused."""
        canvas = self.toggle_canvas
        canvas.delete("all")
        on = not self.engine.paused
        track = GREEN if on else "#B9B3A4"
        canvas.create_oval(2, 2, 34, 32, fill=track, outline=track)
        canvas.create_oval(34, 2, 66, 32, fill=track, outline=track)
        canvas.create_rectangle(18, 2, 50, 32, fill=track, outline=track)
        knob_x = 48 if on else 18
        canvas.create_oval(knob_x - 13, 4, knob_x + 13, 30, fill="white",
                           outline=INK, width=1)
        canvas.create_text(20 if on else 48, 17, text="ON" if on else "OFF",
                           fill="white", font=(FONT, 8, "bold"))
        self.toggle_label.configure(
            text="Listening" if on else "Paused",
            fg=GREEN if on else INK_SOFT)

    def toggle_pause(self):
        paused = not self.engine.paused
        self.store.settings["paused"] = paused
        self.store.save()
        self.engine.set_paused(paused)
        self._draw_toggle()

    def set_paused(self, paused: bool):
        if self.engine.paused != paused:
            self.toggle_pause()

    # ------------------------------------------------------------- list
    def _refresh_list(self):
        for child in self.list_frame.winfo_children():
            child.destroy()
        for snippet in self.store.snippets:
            self._snippet_row(snippet)
        if not self.store.snippets:
            tk.Label(self.list_frame, bg=CREAM, fg=INK_SOFT, font=(FONT, 9),
                     text="No shortcuts yet — tap the big + below, or ask ALO: "
                          "“add shortcut ;;thanks = Thank you!”").pack(pady=16)

    def _snippet_row(self, snippet: Snippet):
        row = tk.Frame(self.list_frame, bg=CARD, highlightbackground=DIVIDER,
                       highlightthickness=1)
        row.pack(fill="x", pady=2)
        check = tk.Label(row, text="✔" if snippet.enabled else "○",
                         bg=CARD, fg=GREEN if snippet.enabled else "#B9B3A4",
                         font=(FONT, 13, "bold"), cursor="hand2", width=2)
        check.pack(side="left", padx=(4, 0), pady=5)
        check.bind("<Button-1>", lambda e, s=snippet: self._toggle_snippet(s))
        trigger = tk.Label(row, text=snippet.trigger, bg=CYAN if snippet.enabled
                           else "#EDE7DA", fg=INK, font=("Consolas", 9, "bold"),
                           padx=6, pady=2)
        trigger.pack(side="left", padx=4)
        name = tk.Label(row, text=snippet.name, bg=CARD,
                        fg=INK if snippet.enabled else INK_SOFT,
                        font=(FONT, 9), anchor="w")
        name.pack(side="left", fill="x", expand=True)
        kind_text = "HTML" if snippet.content_type == CONTENT_HTML else "Text"
        if snippet.trigger_type == TRIGGER_HOTKEY:
            kind_text += " ⌨"
        tk.Label(row, text=kind_text, bg=CARD, fg=INK_SOFT,
                 font=(FONT, 8)).pack(side="right", padx=2)
        delete = tk.Label(row, text="×", bg=CARD, fg="#C0392B",
                          font=(FONT, 14, "bold"), cursor="hand2", width=2)
        delete.pack(side="right", padx=(0, 4))
        delete.bind("<Button-1>", lambda e, s=snippet: self._delete_snippet(s))
        for widget in (row, trigger, name):
            widget.bind("<Double-1>", lambda e, s=snippet: self.open_editor(s))

    def _toggle_snippet(self, snippet: Snippet):
        snippet.enabled = not snippet.enabled
        self._persist()
        self._set_status(f"{snippet.trigger} — {snippet.name}: "
                         f"{'ON ✔' if snippet.enabled else 'OFF'}")

    def _delete_snippet(self, snippet: Snippet):
        if messagebox.askyesno("Delete shortcut",
                               f"Delete '{snippet.trigger}' — {snippet.name}?",
                               parent=self.root):
            self.store.snippets.remove(snippet)
            self._persist()
            self._set_status(f"Deleted {snippet.trigger}.")

    # ------------------------------------------------------------- profile
    def _refresh_profile_card(self):
        names = [p.name for p in self.profiles.profiles]
        self.profile_combo.configure(values=names)
        active = self.profiles.active
        self.profile_combo.set(active.name)
        filled, total = active.completeness()
        missing = active.missing()
        if missing:
            info = (f"{filled}/{total} fields filled · still missing: "
                    f"{describe_missing(missing)}")
        else:
            who = active.full_name or active.name
            info = f"{who} · {filled}/{total} fields filled · ready to fill forms ✔"
        self.profile_info.configure(text=info)

    def _on_profile_pick(self, _event=None):
        name = self.profile_combo.get()
        for profile in self.profiles.profiles:
            if profile.name == name:
                self.profiles.set_active(profile.id)
                break
        self._refresh_profile_card()
        self._set_status(f"Active profile: {self.profiles.active.name}")

    def fill_this_page(self):
        profile = self.profiles.active
        if not self.server.extension_connected():
            self._set_status("Browser extension not connected yet — "
                             "one-time setup (30 seconds).")
            self.open_extension_setup()
            return
        command_id = self.server.queue_fill(
            profile.values(),
            overwrite=bool(self.store.settings.get("overwrite_filled", False)))
        self._fill_pending_id = command_id
        self._set_status(f"Filling the page from your “{profile.name}” profile…")
        self.root.after(20000, self._fill_timeout, command_id)

    def _fill_timeout(self, command_id: str):
        if self._fill_pending_id == command_id:
            self._fill_pending_id = None
            self._set_status("No answer from the extension. Is the browser "
                             "open on a normal web page (not chrome://…)?")
            self._alo_say("I sent the fill command but the extension didn't "
                          "answer. Make sure Chrome/Edge is open on the form "
                          "page, then try “fill this page” again.")

    def _on_fill_result(self, payload: dict):
        self._fill_pending_id = None
        report = (payload or {}).get("report") or payload or {}
        summary = format_fill_report(report)
        self._set_status(summary)
        self._alo_say("👤 " + summary)

    # ------------------------------------------------------------- update
    def check_update(self):
        self._set_status("Checking for the latest SnipKeys…")
        threading.Thread(
            target=lambda: self._queue.put(
                ("update_result", update.check_for_update())),
            daemon=True).start()

    def _on_update_result(self, result: dict):
        self._set_status(result["message"])
        if result["status"] == "newer":
            if messagebox.askyesno("Update SnipKeys", result["message"] +
                                   "\n\nOpen the download page now?",
                                   parent=self.root):
                webbrowser.open(result["url"])
        elif result["status"] == "latest":
            messagebox.showinfo("Update SnipKeys", result["message"],
                                parent=self.root)
        else:
            messagebox.showwarning("Update SnipKeys", result["message"],
                                   parent=self.root)

    # ------------------------------------------------------------- ALO
    def toggle_alo(self):
        self._alo_visible = not self._alo_visible
        (self.alo_view if self._alo_visible else self.main_view).lift()
        if self._alo_visible:
            self.chat_entry.focus_set()

    def _chat_add(self, who: str, text: str, tag: str):
        self.chat.configure(state="normal")
        self.chat.insert("end", who + "\n", ("who", tag))
        self.chat.insert("end", text + "\n\n", tag)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _alo_say(self, text: str):
        self._chat_add("🤖 ALO", text, "alo")

    def _alo_send(self):
        text = self.chat_entry.get().strip()
        if not text:
            return
        self.chat_entry.delete(0, "end")
        self._alo_handle(text)

    def _alo_handle(self, text: str):
        if not self._alo_visible:
            self.toggle_alo()
        self._chat_add("You", text, "user")
        command = alo_brain.parse_command(text)
        action = command["action"]
        profile = self.profiles.active

        if action == "help":
            self._alo_say(alo_brain.HELP_TEXT)
        elif action == "fill":
            self._alo_say("On it — filling the page you're on from your "
                          f"“{profile.name}” profile…")
            self.fill_this_page()
        elif action == "missing":
            self._alo_say(alo_brain.missing_reply(profile))
        elif action == "variables":
            self._alo_say(alo_brain.variables_reply())
        elif action == "list":
            if not self.store.snippets:
                self._alo_say("No shortcuts yet. Try: add shortcut "
                              ";;thanks = Thank you so much!")
            else:
                lines = [f"• {s.trigger} — {s.name}"
                         f"{'' if s.enabled else ' (off)'}"
                         for s in self.store.snippets]
                self._alo_say("Your shortcuts:\n" + "\n".join(lines))
        elif action == "pause":
            self.set_paused(True)
            self._alo_say("Paused ⏸ Shortcuts won't fire until you say "
                          "“resume” or flip the switch ON.")
        elif action == "resume":
            self.set_paused(False)
            self._alo_say("Listening again ✔ Type a shortcut anywhere.")
        elif action == "set_field":
            key, value = command["key"], command["value"]
            setattr(profile, key, value)
            self.profiles.save()
            self._refresh_profile_card()
            label = FIELD_LABELS.get(key, key)
            self._alo_say(f"Saved ✔ Your {label.lower()} is now: {value}\n"
                          + alo_brain.missing_reply(profile))
        elif action == "add_snippet":
            self._alo_add_snippet(command["trigger"], command["content"])
        else:
            self._alo_freeform(text)

    def _alo_add_snippet(self, trigger: str, content: str):
        is_hotkey = "+" in trigger and all(
            part in ("ctrl", "alt", "shift", "win") or len(part) <= 3
            for part in trigger.lower().split("+"))
        if is_hotkey:
            ok, normalized, msg = validate_hotkey(trigger)
            if not ok:
                self._alo_say("That hotkey won't work: " + msg)
                return
            trigger, ttype = normalized, TRIGGER_HOTKEY
        else:
            ok, msg = validate_abbreviation(trigger)
            if not ok:
                self._alo_say("That shortcut won't work: " + msg)
                return
            ttype = TRIGGER_ABBREV
        snippet = Snippet(name=content[:40], trigger_type=ttype,
                          trigger=trigger, content=content)
        dupe = self.store.duplicate_trigger(snippet)
        if dupe:
            self._alo_say(f"“{trigger}” already belongs to “{dupe.name}”. "
                          "Double-click it in the list to change it, or pick "
                          "another shortcut.")
            return
        self.store.snippets.append(snippet)
        self._persist()
        self._alo_say(f"Done ✔ Type {trigger} anywhere and I'll paste: "
                      f"“{content[:80]}”")

    def _alo_freeform(self, text: str):
        endpoint = str(self.store.settings.get("alo_endpoint") or "").strip()
        model = str(self.store.settings.get("alo_model") or "").strip()
        if not endpoint or not model:
            self._alo_say(alo_brain.unknown_reply())
            return
        profile = self.profiles.active
        # Only a light summary goes to the brain — never address/phone.
        summary = (f"name={profile.full_name}, company={profile.company}, "
                   f"job_title={profile.job_title}, "
                   f"profile={profile.name}")
        self._alo_say("Thinking… 🤔")

        def work():
            try:
                reply = alo_brain.ask_llm(
                    endpoint, model,
                    str(self.store.settings.get("alo_api_key") or ""),
                    text, profile_summary=summary)
            except RuntimeError as exc:
                reply = str(exc) + "\n" + alo_brain.HELP_TEXT
            self._queue.put(("alo_reply", reply))

        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------- show/hide/tray
    def _on_unmap(self, event):
        if event.widget is self.root and self.root.state() == "iconic" \
                and not self._quitting:
            self.root.after(50, self.hide)

    def hide(self):
        self.root.withdraw()
        if self._tray is None and IS_WINDOWS:
            self.root.deiconify()
            self._set_status("Tray icon unavailable — window kept visible. "
                             "Use the ON/OFF switch, or quit from the taskbar.")

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def toggle_visible(self):
        if self.root.state() == "withdrawn":
            self.show()
        else:
            self.hide()

    def quit(self):
        self._quitting = True
        self.engine.stop()
        try:
            self.server.stop()
        except Exception:
            pass
        if self._tray is not None:
            try:
                self._tray.stop()
            except Exception:
                pass
        self.root.destroy()

    def _start_tray(self):
        if not IS_WINDOWS:
            return
        try:
            import pystray
            from PIL import Image
            ico = ASSETS / "icon.png"
            image = Image.open(ico) if ico.exists() else None
            if image is None:
                from .icon import make_icon
                image = make_icon(64)
            menu = pystray.Menu(
                pystray.MenuItem("Show SnipKeys",
                                 lambda: self._queue.put(("show", None)),
                                 default=True),
                pystray.MenuItem("👤 Fill this page",
                                 lambda: self._queue.put(("fill", None))),
                pystray.MenuItem("🤖 Ask ALO",
                                 lambda: self._queue.put(("alo", None))),
                pystray.MenuItem("Pause / Resume",
                                 lambda: self._queue.put(("pause", None))),
                pystray.MenuItem("Quit",
                                 lambda: self._queue.put(("quit", None))),
            )
            self._tray = pystray.Icon("TNetSnipKeys", image, "TNet SnipKeys", menu)
            threading.Thread(target=self._tray.run, daemon=True).start()
        except Exception as exc:
            self._tray = None
            self._set_status(f"Tray icon unavailable ({exc}). Window stays visible.")

    # ------------------------------------------------------------- dialogs
    def _dialog(self, title: str, geometry: str) -> tk.Toplevel | None:
        if self._dialog_open or self._editor_open:
            return None
        self._dialog_open = True
        win = tk.Toplevel(self.root)
        win.title(title)
        win.geometry(geometry)
        win.configure(bg=CREAM)
        win.transient(self.root)
        win.grab_set()

        def close():
            self._dialog_open = False
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", close)
        win.close = close  # type: ignore[attr-defined]
        return win

    def open_settings(self):
        win = self._dialog("SnipKeys Settings ⚙", "520x640")
        if win is None:
            return
        pad = {"padx": 14, "pady": 3}

        def heading(text):
            tk.Label(win, text=text, bg=CREAM, fg=INK,
                     font=(FONT, 11, "bold")).pack(anchor="w", padx=14,
                                                   pady=(12, 2))

        heading("General")
        var_restore = tk.BooleanVar(
            value=bool(self.store.settings.get("restore_clipboard", True)))
        var_top = tk.BooleanVar(
            value=bool(self.store.settings.get("always_on_top", True)))
        var_overwrite = tk.BooleanVar(
            value=bool(self.store.settings.get("overwrite_filled", False)))
        var_start = tk.BooleanVar(value=autostart.is_enabled())

        def save_general():
            self.store.settings["restore_clipboard"] = bool(var_restore.get())
            self.store.settings["always_on_top"] = bool(var_top.get())
            self.store.settings["overwrite_filled"] = bool(var_overwrite.get())
            self.root.attributes("-topmost", bool(var_top.get()))
            self.store.save()

        for text, var in (
                ("Restore my old clipboard after pasting", var_restore),
                ("Keep SnipKeys always on top", var_top),
                ("Fill this page: also replace fields that are already filled",
                 var_overwrite)):
            tk.Checkbutton(win, text=text, bg=CREAM, variable=var,
                           command=save_general).pack(anchor="w", **pad)

        def toggle_autostart():
            try:
                autostart.set_enabled(bool(var_start.get()))
                self.store.settings["start_with_windows"] = bool(var_start.get())
                self.store.save()
            except Exception as exc:
                messagebox.showerror("Start with Windows", str(exc), parent=win)
                var_start.set(autostart.is_enabled())

        tk.Checkbutton(win, text="Start with Windows", bg=CREAM,
                       variable=var_start,
                       command=toggle_autostart).pack(anchor="w", **pad)

        hk = tk.Frame(win, bg=CREAM)
        hk.pack(fill="x", **pad)
        tk.Label(hk, text="Show/hide hotkey:", bg=CREAM).pack(side="left")
        hotkey_entry = ttk.Entry(hk, width=16)
        hotkey_entry.insert(0, self.store.settings.get("show_hide_hotkey",
                                                       "ctrl+alt+s"))
        hotkey_entry.pack(side="left", padx=4)

        def apply_hotkey():
            raw = hotkey_entry.get().strip()
            if raw:
                ok, normalized, msg = validate_hotkey(raw)
                if not ok:
                    messagebox.showerror("Show/hide hotkey", msg, parent=win)
                    return
            else:
                normalized = ""
            err = self.engine.set_show_hide_hotkey(
                normalized, lambda: self._queue.put(("toggle", None)))
            if err:
                messagebox.showerror("Show/hide hotkey", err, parent=win)
                return
            self.store.settings["show_hide_hotkey"] = normalized
            self.store.save()
            hotkey_entry.delete(0, "end")
            hotkey_entry.insert(0, normalized)
            self._set_status(f"Show/hide hotkey: {normalized or '(none)'}")

        ttk.Button(hk, text="Apply", command=apply_hotkey).pack(side="left")

        heading("Backup (shortcuts + profiles)")
        brow = tk.Frame(win, bg=CREAM)
        brow.pack(anchor="w", **pad)
        ttk.Button(brow, text="⬇ Export backup",
                   command=lambda: self._export_backup(win)).pack(side="left", padx=2)
        ttk.Button(brow, text="⬆ Import backup",
                   command=lambda: self._import_backup(win)).pack(side="left", padx=2)
        tk.Label(win, bg=CREAM, fg=INK_SOFT, font=(FONT, 8), wraplength=490,
                 justify="left",
                 text="The backup contains your profile (address, phone…) — "
                      "keep the file somewhere private.").pack(anchor="w", **pad)

        heading("Browser extension (Fill this page)")
        tk.Label(win, bg=CREAM, fg=INK_SOFT, font=(FONT, 8), wraplength=490,
                 justify="left",
                 text="Pairing token — paste this once into the extension "
                      "options. It stops websites from asking SnipKeys for "
                      "your profile.").pack(anchor="w", **pad)
        trow = tk.Frame(win, bg=CREAM)
        trow.pack(fill="x", **pad)
        token_entry = ttk.Entry(trow, font=("Consolas", 9))
        token_entry.insert(0, str(self.store.settings.get("pairing_token", "")))
        token_entry.configure(state="readonly")
        token_entry.pack(side="left", fill="x", expand=True)

        def copy_token():
            self.root.clipboard_clear()
            self.root.clipboard_append(str(self.store.settings.get("pairing_token", "")))
            self._set_status("Pairing token copied — paste it into the "
                             "extension options.")

        def regenerate():
            if not messagebox.askyesno(
                    "New pairing token?",
                    "The extension will stop working until you paste the "
                    "new token into its options. Continue?", parent=win):
                return
            token = generate_token()
            self.store.settings["pairing_token"] = token
            self.store.save()
            self.server.set_token(token)
            token_entry.configure(state="normal")
            token_entry.delete(0, "end")
            token_entry.insert(0, token)
            token_entry.configure(state="readonly")

        ttk.Button(trow, text="Copy", command=copy_token).pack(side="left", padx=4)
        ttk.Button(trow, text="Regenerate", command=regenerate).pack(side="left")
        erow = tk.Frame(win, bg=CREAM)
        erow.pack(anchor="w", **pad)
        ttk.Button(erow, text="🧩 Extension setup steps",
                   command=lambda: (win.close(), self.open_extension_setup())
                   ).pack(side="left", padx=2)
        ttk.Button(erow, text="📂 Open extension folder",
                   command=self._open_extension_folder).pack(side="left", padx=2)
        connected = "connected ✔" if self.server.extension_connected() \
            else "not connected yet"
        tk.Label(win, bg=CREAM, fg=INK_SOFT, font=(FONT, 8),
                 text=f"Extension status: {connected} · "
                      f"local port {self.server.port}").pack(anchor="w", **pad)

        heading("ALO's optional brain (no key needed for commands)")
        tk.Label(win, bg=CREAM, fg=INK_SOFT, font=(FONT, 8), wraplength=490,
                 justify="left",
                 text="Leave empty and ALO answers with her built-in commands. "
                      "Or point her at an OpenAI-compatible endpoint — a local "
                      "Ollama (http://localhost:11434/v1) keeps everything on "
                      "this computer. ⚠ A remote endpoint receives what you "
                      "type to ALO (never your address/phone automatically), "
                      "so only use one you trust.").pack(anchor="w", **pad)
        entries = {}
        for key, label in (("alo_endpoint", "Endpoint"),
                           ("alo_model", "Model"),
                           ("alo_api_key", "API key (if needed)")):
            row = tk.Frame(win, bg=CREAM)
            row.pack(fill="x", **pad)
            tk.Label(row, text=label + ":", bg=CREAM, width=18,
                     anchor="w").pack(side="left")
            entry = ttk.Entry(row, show="•" if "key" in key else "")
            entry.insert(0, str(self.store.settings.get(key) or ""))
            entry.pack(side="left", fill="x", expand=True)
            entries[key] = entry

        def save_brain():
            for key, entry in entries.items():
                self.store.settings[key] = entry.get().strip()
            self.store.save()
            self._set_status("ALO brain settings saved.")
            win.close()

        btns = tk.Frame(win, bg=CREAM)
        btns.pack(fill="x", padx=14, pady=14)
        ttk.Button(btns, text="Save & close", style="Accent.TButton",
                   command=save_brain).pack(side="right", padx=4)
        ttk.Button(btns, text="Close", command=win.close).pack(side="right", padx=4)

    def _export_backup(self, parent):
        path = filedialog.asksaveasfilename(
            parent=parent, title="Export SnipKeys backup",
            defaultextension=".json", filetypes=[("JSON backup", "*.json")],
            initialfile="tnet-snipkeys-backup.json")
        if path:
            export_backup(self.store, self.profiles, Path(path))
            self._set_status(f"Backup saved: {path}")

    def _import_backup(self, parent):
        path = filedialog.askopenfilename(
            parent=parent, title="Import SnipKeys backup",
            filetypes=[("JSON backup", "*.json")])
        if not path:
            return
        if not messagebox.askyesno(
                "Import backup",
                "Replace ALL current shortcuts (and profiles, if the backup "
                "has them) with the ones in this file?", parent=parent):
            return
        try:
            store, profiles_data = import_backup(Path(path),
                                                 target=self.store.path)
        except Exception as exc:
            messagebox.showerror("Import failed", str(exc), parent=parent)
            return
        self.store = store
        self.engine.store = store
        if profiles_data:
            self.profiles = ProfileStore.from_dict(
                profiles_data, path=self.profiles.path)
            self.profiles.save()
        # Keep the running server's token in sync with imported settings.
        token = str(store.settings.get("pairing_token") or "")
        if token:
            self.server.set_token(token)
        self.engine.set_paused(bool(store.settings.get("paused")))
        self._draw_toggle()
        self.engine.refresh()
        self._refresh_list()
        self._refresh_profile_card()
        self._set_status("Backup imported ✔")

    def _open_extension_folder(self):
        folder = str(EXTENSION_DIR)
        try:
            if IS_WINDOWS:
                os.startfile(folder)  # noqa: S606 - user asked to open it
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception:
            self._set_status(f"Extension folder: {folder}")

    def open_extension_setup(self):
        win = self._dialog("🧩 One-time browser setup (30 seconds)", "540x560")
        if win is None:
            return
        steps = (
            "A desktop app can't see inside a web page — this tiny browser "
            "extension does the filling, and talks only to SnipKeys on this "
            "computer (127.0.0.1). Nothing goes to the internet.\n\n"
            "1. Open Chrome or Edge and go to  chrome://extensions\n"
            "   (Edge:  edge://extensions)\n"
            "2. Turn ON “Developer mode” (top-right toggle).\n"
            "3. Click “Load unpacked” and choose this folder:\n"
            f"   {EXTENSION_DIR}\n"
            "4. Click the extension's “Details → Extension options”\n"
            "   (or its toolbar icon → Options).\n"
            "5. Paste the pairing token (Settings ⚙ → Copy) and Save,\n"
            "   then “Test connection” and “Grant page access” → Allow.\n"
            "   (Grant lets this desktop button fill pages; the\n"
            "   extension's own popup button works without it.)\n"
            "6. Open any form (job application, signup…) and click\n"
            "   “👤 Fill this page” here — or the extension's own button.\n\n"
            "ALO fills only empty fields, never passwords, and tells you "
            "exactly what she filled and skipped."
        )
        tk.Label(win, text=steps, bg=CREAM, fg=INK, font=(FONT, 10),
                 justify="left", wraplength=505).pack(padx=16, pady=14,
                                                      anchor="w")
        row = tk.Frame(win, bg=CREAM)
        row.pack(fill="x", padx=16, pady=6)
        ttk.Button(row, text="📂 Open extension folder",
                   command=self._open_extension_folder).pack(side="left", padx=2)

        def copy_token():
            self.root.clipboard_clear()
            self.root.clipboard_append(
                str(self.store.settings.get("pairing_token", "")))
            self._set_status("Pairing token copied — paste it into the "
                             "extension options.")

        ttk.Button(row, text="Copy pairing token",
                   command=copy_token).pack(side="left", padx=2)
        ttk.Button(row, text="Done", style="Accent.TButton",
                   command=win.close).pack(side="right", padx=2)

    # ------------------------------------------------------- profile editor
    def open_profile_editor(self):
        win = self._dialog("👤 My Profile", "520x680")
        if win is None:
            return
        profile = self.profiles.active

        top = tk.Frame(win, bg=CREAM)
        top.pack(fill="x", padx=14, pady=(10, 2))
        tk.Label(top, text="Profile:", bg=CREAM, fg=INK,
                 font=(FONT, 10, "bold")).pack(side="left")
        combo = ttk.Combobox(top, state="readonly", width=18,
                             values=[p.name for p in self.profiles.profiles])
        combo.set(profile.name)
        combo.pack(side="left", padx=6)

        entries: dict[str, ttk.Entry] = {}
        name_entry = ttk.Entry(top, width=18)
        name_entry.insert(0, profile.name)
        name_entry.pack(side="left", padx=4)

        # Scrollable field list, grouped.
        wrap = tk.Frame(win, bg=CREAM)
        wrap.pack(fill="both", expand=True, padx=14, pady=4)
        canvas = tk.Canvas(wrap, bg=CREAM, highlightthickness=0)
        scroll = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
        form = tk.Frame(canvas, bg=CREAM)
        form.bind("<Configure>",
                  lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        window_id = canvas.create_window((0, 0), window=form, anchor="nw")
        canvas.bind("<Configure>",
                    lambda e: canvas.itemconfigure(window_id, width=e.width))
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        def load_fields(p: Profile):
            name_entry.delete(0, "end")
            name_entry.insert(0, p.name)
            for key, entry in entries.items():
                entry.delete(0, "end")
                entry.insert(0, p.value(key))

        current_group = None
        for key, label, group in PROFILE_FIELDS:
            if group != current_group:
                current_group = group
                tk.Label(form, text=group, bg=CREAM, fg=BLUE,
                         font=(FONT, 10, "bold")).pack(anchor="w", pady=(10, 2))
            row = tk.Frame(form, bg=CREAM)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=label, bg=CREAM, fg=INK, width=26,
                     anchor="w", font=(FONT, 9)).pack(side="left")
            entry = ttk.Entry(row)
            entry.pack(side="left", fill="x", expand=True)
            entries[key] = entry
        tk.Label(form, bg=CREAM, fg=INK_SOFT, font=(FONT, 8), wraplength=460,
                 justify="left",
                 text="Full name and full address are built automatically. "
                      "Everything stays on this computer — SnipKeys never "
                      "uploads your profile.").pack(anchor="w", pady=10)
        load_fields(profile)

        def collect() -> Profile:
            p = self.profiles.active
            p.name = name_entry.get().strip() or p.name
            for key, entry in entries.items():
                setattr(p, key, entry.get().strip())
            return p

        def save(close_after=True):
            p = collect()
            self.profiles.save()
            self._refresh_profile_card()
            self._set_status(f"Profile “{p.name}” saved ✔")
            if close_after:
                win.close()

        def switch(_event=None):
            collect()
            self.profiles.save()
            for p in self.profiles.profiles:
                if p.name == combo.get():
                    self.profiles.set_active(p.id)
                    break
            combo.configure(values=[p.name for p in self.profiles.profiles])
            load_fields(self.profiles.active)
            self._refresh_profile_card()

        combo.bind("<<ComboboxSelected>>", switch)

        def new_profile():
            collect()
            name = f"Profile {len(self.profiles.profiles) + 1}"
            p = self.profiles.add(name)
            combo.configure(values=[x.name for x in self.profiles.profiles])
            combo.set(p.name)
            load_fields(p)
            self._refresh_profile_card()

        def duplicate_profile():
            collect()
            p = self.profiles.duplicate(self.profiles.active.id)
            if p:
                combo.configure(values=[x.name for x in self.profiles.profiles])
                combo.set(p.name)
                load_fields(p)
                self._refresh_profile_card()

        def delete_profile():
            p = self.profiles.active
            if len(self.profiles.profiles) <= 1:
                messagebox.showinfo("Keep one profile",
                                    "You need at least one profile — edit "
                                    "this one instead.", parent=win)
                return
            if messagebox.askyesno("Delete profile",
                                   f"Delete the “{p.name}” profile and "
                                   "everything in it?", parent=win):
                self.profiles.delete(p.id)
                combo.configure(values=[x.name for x in self.profiles.profiles])
                combo.set(self.profiles.active.name)
                load_fields(self.profiles.active)
                self._refresh_profile_card()

        btns = tk.Frame(win, bg=CREAM)
        btns.pack(fill="x", padx=14, pady=10)
        ttk.Button(btns, text="+ New", command=new_profile).pack(side="left", padx=2)
        ttk.Button(btns, text="Duplicate",
                   command=duplicate_profile).pack(side="left", padx=2)
        ttk.Button(btns, text="Delete",
                   command=delete_profile).pack(side="left", padx=2)
        ttk.Button(btns, text="Save profile", style="Accent.TButton",
                   command=save).pack(side="right", padx=2)
        ttk.Button(btns, text="Cancel", command=win.close).pack(side="right", padx=2)

    # ------------------------------------------------------- snippet editor
    def open_editor(self, snippet: Snippet | None):
        if self._editor_open or self._dialog_open:
            return
        self._editor_open = True
        win = tk.Toplevel(self.root)
        win.title("Add shortcut" if snippet is None else f"Edit — {snippet.name}")
        win.geometry("560x640")
        win.configure(bg=CREAM)
        win.transient(self.root)
        win.grab_set()

        def close():
            self._editor_open = False
            win.destroy()

        win.protocol("WM_DELETE_WINDOW", close)
        pad = {"padx": 12, "pady": 3}

        tk.Label(win, text="Name (for your list)", bg=CREAM, fg=INK,
                 font=(FONT, 9, "bold")).pack(anchor="w", **pad)
        name_entry = ttk.Entry(win)
        name_entry.pack(fill="x", **pad)
        name_entry.insert(0, snippet.name if snippet else "")

        tk.Label(win, text="How does it fire?", bg=CREAM, fg=INK,
                 font=(FONT, 9, "bold")).pack(anchor="w", **pad)
        var_ttype = tk.StringVar(value=snippet.trigger_type if snippet
                                 else TRIGGER_ABBREV)
        trow = tk.Frame(win, bg=CREAM)
        trow.pack(anchor="w", **pad)
        tk.Radiobutton(trow, text="I type it  (e.g. ;;sig or 111)", bg=CREAM,
                       variable=var_ttype, value=TRIGGER_ABBREV).pack(side="left")
        tk.Radiobutton(trow, text="Hotkey  (e.g. ctrl+f1, alt+1)", bg=CREAM,
                       variable=var_ttype, value=TRIGGER_HOTKEY).pack(side="left",
                                                                      padx=10)
        trigger_entry = ttk.Entry(win, font=("Consolas", 11))
        trigger_entry.pack(fill="x", **pad)
        trigger_entry.insert(0, snippet.trigger if snippet else "")
        tk.Label(win, bg=CREAM, fg="#8a5a00", font=(FONT, 8), wraplength=530,
                 justify="left",
                 text="Tip: short triggers like 111 fire inside longer numbers "
                      "(9111 → 111). A prefix like ;; or zz is safer.").pack(
                          anchor="w", **pad)

        tk.Label(win, text="What gets pasted?  "
                           "({{profile.phone}} etc. fill from your profile)",
                 bg=CREAM, fg=INK, font=(FONT, 9, "bold")).pack(anchor="w", **pad)
        var_ctype = tk.StringVar(value=snippet.content_type if snippet
                                 else CONTENT_TEXT)
        crow = tk.Frame(win, bg=CREAM)
        crow.pack(anchor="w", **pad)
        tk.Radiobutton(crow, text="Plain text", bg=CREAM, variable=var_ctype,
                       value=CONTENT_TEXT).pack(side="left")
        tk.Radiobutton(crow, text="Rich HTML (formatted email)", bg=CREAM,
                       variable=var_ctype, value=CONTENT_HTML).pack(side="left",
                                                                    padx=10)
        fmt = tk.Frame(win, bg=CREAM)
        fmt.pack(anchor="w", **pad)
        tk.Label(fmt, text="Format selection:", bg=CREAM,
                 font=(FONT, 8)).pack(side="left")
        text = tk.Text(win, height=13, wrap="word", font=("Consolas", 10),
                       undo=True)
        text.pack(fill="both", expand=True, **pad)
        text.insert("1.0", snippet.content if snippet else "")

        def wrap_selection(before: str, after: str):
            try:
                sel = text.get("sel.first", "sel.last")
                start, end = text.index("sel.first"), text.index("sel.last")
            except tk.TclError:
                sel, start, end = "text", text.index("insert"), text.index("insert")
            text.delete(start, end)
            text.insert(start, before + sel + after)
            var_ctype.set(CONTENT_HTML)
            text.focus_set()

        for label, before, after in (
                ("Bold", "<b>", "</b>"), ("Italic", "<i>", "</i>"),
                ("Underline", "<u>", "</u>"),
                ("Link", '<a href="https://">', "</a>"),
                ("Blue", '<span style="color:#2F6BF0">', "</span>"),
                ("Line break", "<br>", "")):
            ttk.Button(fmt, text=label,
                       command=lambda b=before, a=after: wrap_selection(b, a)
                       ).pack(side="left", padx=2)

        # Insert-profile-variable menu
        var_row = tk.Frame(win, bg=CREAM)
        var_row.pack(anchor="w", **pad)
        tk.Label(var_row, text="Insert from profile:", bg=CREAM,
                 font=(FONT, 8)).pack(side="left")
        var_choice = ttk.Combobox(
            var_row, state="readonly", width=22,
            values=["{{profile." + k + "}}" for k in (
                "full_name", "first_name", "last_name", "email", "phone",
                "linkedin", "website", "company", "job_title",
                "full_address", "city", "state", "zip", "country")])
        var_choice.set("{{profile.phone}}")
        var_choice.pack(side="left", padx=4)
        ttk.Button(var_row, text="Insert",
                   command=lambda: text.insert("insert", var_choice.get())
                   ).pack(side="left")

        captured = {"plain": snippet.plain_text if snippet else ""}

        def capture():
            try:
                data = clipboard_win.capture_clipboard()
            except Exception as exc:
                messagebox.showerror("Capture from clipboard", str(exc),
                                     parent=win)
                return
            if data["html"]:
                var_ctype.set(CONTENT_HTML)
                captured["plain"] = data["text"]
                text.delete("1.0", "end")
                text.insert("1.0", data["html"])
                messagebox.showinfo(
                    "Captured ✔",
                    "Formatted content captured (colors, links and layout "
                    "kept). Give it a name + shortcut, then Save.\n\n"
                    "Note: images only survive if they live on the web "
                    "(a URL).", parent=win)
            elif data["text"]:
                var_ctype.set(CONTENT_TEXT)
                captured["plain"] = ""
                text.delete("1.0", "end")
                text.insert("1.0", data["text"])
                messagebox.showinfo("Captured ✔",
                                    "Plain text captured from your clipboard.",
                                    parent=win)
            else:
                messagebox.showwarning(
                    "Nothing to capture",
                    "Your clipboard is empty. First select the formatted "
                    "content and press Ctrl+C, then click Capture again.",
                    parent=win)

        cap_row = tk.Frame(win, bg=CREAM)
        cap_row.pack(fill="x", **pad)
        ttk.Button(cap_row, text="📋 Capture from clipboard (formatted email / website)",
                   style="Accent.TButton", command=capture).pack(side="left")

        def save():
            name = name_entry.get().strip() or "Untitled"
            trigger_raw = trigger_entry.get().strip()
            content = text.get("1.0", "end-1c")
            if not content.strip():
                messagebox.showerror("Empty content",
                                     "Type or capture what should be pasted.",
                                     parent=win)
                return
            if var_ttype.get() == TRIGGER_HOTKEY:
                ok, trigger, msg = validate_hotkey(trigger_raw)
                if not ok:
                    messagebox.showerror("Hotkey problem", msg, parent=win)
                    return
            else:
                trigger = trigger_raw
                ok, msg = validate_abbreviation(trigger)
                if not ok:
                    messagebox.showerror("Shortcut problem", msg, parent=win)
                    return
                if msg and not messagebox.askyesno(
                        "Sure about this shortcut?",
                        msg + "\n\nUse it anyway?", parent=win):
                    return
            plain = captured["plain"]
            if var_ctype.get() == CONTENT_HTML and not plain:
                plain = html_to_plain_text(content)
            candidate = Snippet(
                name=name, trigger_type=var_ttype.get(), trigger=trigger,
                content_type=var_ctype.get(), content=content, plain_text=plain,
                enabled=snippet.enabled if snippet else True,
                id=snippet.id if snippet else Snippet(name=name).id)
            dupe = self.store.duplicate_trigger(candidate)
            if dupe:
                messagebox.showerror(
                    "Already used",
                    f"'{trigger}' already belongs to '{dupe.name}'. "
                    "Pick a different shortcut, or edit that one instead.",
                    parent=win)
                return
            conflicts = self.store.prefix_conflicts(candidate)
            if conflicts and not messagebox.askyesno(
                    "Overlapping shortcuts",
                    "One of these is the start of the other, so the SHORTER "
                    "one will always fire first:\n" +
                    "\n".join(f"  {c.trigger} — {c.name}" for c in conflicts) +
                    f"\n  {trigger} — {name}\n\nSave anyway?", parent=win):
                return
            if snippet is None:
                self.store.snippets.append(candidate)
            else:
                idx = self.store.snippets.index(snippet)
                self.store.snippets[idx] = candidate
            self._persist()
            self._set_status(f"Saved {trigger} → {name}. Try it anywhere!")
            close()

        btns = tk.Frame(win, bg=CREAM)
        btns.pack(fill="x", padx=12, pady=10)
        ttk.Button(btns, text="Save shortcut", style="Accent.TButton",
                   command=save).pack(side="right", padx=4)
        ttk.Button(btns, text="Cancel", command=close).pack(side="right", padx=4)
        name_entry.focus_set()


def main() -> int:
    store = Store.load()
    profile_store = ProfileStore.load()
    root = tk.Tk()
    SnipKeysApp(root, store, profile_store)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
