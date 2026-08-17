"""Small themed modal dialog matching the widget's black/red styling."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from themes import dark_red as theme


class ThemedDialog:
    """A borderless dialog with a red outline, message text, and optional buttons."""

    def __init__(self, parent: tk.Misc, title: str, message: str, width: int = 320) -> None:
        self.parent = parent
        self.width = width
        self._closed = False

        self.window = tk.Toplevel(parent)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.configure(bg=theme.BORDER)
        self.window.attributes("-topmost", True)
        self.window.transient(parent)

        # The outer frame's background acts as the 1px border.
        inner = tk.Frame(self.window, bg=theme.BACKGROUND)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        body = tk.Frame(inner, bg=theme.BACKGROUND)
        body.pack(fill="both", expand=True, padx=16, pady=14)

        self.title_label = tk.Label(
            body,
            text=title,
            bg=theme.BACKGROUND,
            fg=theme.TEXT_BRIGHT,
            font=theme.FONT_SECTION,
            anchor="w",
            justify="left",
        )
        self.title_label.pack(anchor="w")

        self.message_label = tk.Label(
            body,
            text=message,
            bg=theme.BACKGROUND,
            fg=theme.TEXT,
            font=theme.FONT_BODY,
            anchor="w",
            justify="left",
            wraplength=width - 32,
        )
        self.message_label.pack(anchor="w", pady=(8, 0))

        self.button_row = tk.Frame(body, bg=theme.BACKGROUND)
        self.button_row.pack(anchor="e", pady=(14, 0))

        self._drag_offset = (0, 0)
        for widget in (self.window, inner, body, self.title_label, self.message_label):
            widget.bind("<Button-1>", self._start_drag, add="+")
            widget.bind("<B1-Motion>", self._on_drag, add="+")

    def add_button(self, text: str, command: Callable[[], None], primary: bool = False) -> tk.Label:
        button = tk.Label(
            self.button_row,
            text=f"  {text}  ",
            bg=theme.ACCENT if primary else theme.BACKGROUND,
            fg=theme.TEXT_BRIGHT if primary else theme.TEXT,
            font=theme.FONT_SMALL,
            cursor="hand2",
            padx=6,
            pady=3,
        )
        button.pack(side="left", padx=(8, 0))
        button.bind("<Button-1>", lambda _event: command())
        return button

    def clear_buttons(self) -> None:
        for child in self.button_row.winfo_children():
            child.destroy()

    def set_message(self, message: str) -> None:
        if not self._closed:
            self.message_label.config(text=message)

    def show(self) -> None:
        self.window.update_idletasks()
        width = max(self.width, self.window.winfo_reqwidth())
        height = self.window.winfo_reqheight()

        parent_x = self.parent.winfo_rootx()
        parent_y = self.parent.winfo_rooty()
        parent_w = self.parent.winfo_width()
        parent_h = self.parent.winfo_height()

        x = parent_x + (parent_w - width) // 2
        y = parent_y + (parent_h - height) // 2
        self.window.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
        self.window.deiconify()
        self.window.lift()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self.window.destroy()

    @property
    def closed(self) -> bool:
        return self._closed

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_offset = (
            event.x_root - self.window.winfo_x(),
            event.y_root - self.window.winfo_y(),
        )

    def _on_drag(self, event: tk.Event) -> None:
        x = event.x_root - self._drag_offset[0]
        y = event.y_root - self._drag_offset[1]
        self.window.geometry(f"+{x}+{y}")
