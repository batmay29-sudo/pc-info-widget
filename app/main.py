"""PC info widget — time and CPU/GPU temps."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
import tkinter.font as tkfont
from datetime import datetime
from tkinter import ttk

from app.config import load_config, save_config
from app.dialog import ThemedDialog
from app.hardware import fetch_hardware, format_temp
from app.updater import (
    UpdateError,
    UpdateInfo,
    check_for_update,
    download_installer,
    launch_installer,
)
from app.version import get_version
from app.window_shape import apply_rounded_region, draw_rounded_panel
from themes import dark_red as theme

# Floors only; the effective minimum is measured from the laid-out content.
MIN_WIDTH = 300
MIN_HEIGHT = 160
RESIZE_EDGE = 10
RESIZE_CURSORS = {
    "n": "sb_v_double_arrow",
    "s": "sb_v_double_arrow",
    "e": "sb_h_double_arrow",
    "w": "sb_h_double_arrow",
    "ne": "size_ne_sw",
    "sw": "size_ne_sw",
    "nw": "size_nw_se",
    "se": "size_nw_se",
}

FAHRENHEIT_ALIASES = {"f", "fahrenheit"}
DAY_FIRST_ALIASES = {"dmy", "ddmmyy", "dd/mm/yy"}


def _unit_label(unit: str) -> str:
    return "°F" if unit.lower() in FAHRENHEIT_ALIASES else "°C"


def _flip_unit(unit: str) -> str:
    return "celsius" if unit.lower() in FAHRENHEIT_ALIASES else "fahrenheit"


class InfoApp:
    def __init__(self) -> None:
        self.config = load_config()
        self.root = tk.Tk()
        self.root.title("PC Info")
        theme.resolve_fonts(self.root)
        self.root.configure(bg=theme.BACKGROUND, highlightthickness=0, bd=0)
        width = max(MIN_WIDTH, int(self.config["window_width"]))
        height = max(MIN_HEIGHT, int(self.config["window_height"]))
        self.root.geometry(
            f"{width}x{height}"
            f"+{int(self.config['window_x'])}+{int(self.config['window_y'])}"
        )
        self.root.resizable(False, False)

        if self.config.get("always_on_top", True):
            self.root.attributes("-topmost", True)

        if self.config.get("frameless", True):
            self.root.overrideredirect(True)

        self._drag_offset_x = 0
        self._drag_offset_y = 0
        self._hardware_snapshot = None
        self._results: queue.Queue[tuple[str, object]] = queue.Queue()
        self._locked = tk.BooleanVar(value=bool(self.config.get("locked", False)))
        self._size_locked = tk.BooleanVar(value=bool(self.config.get("size_locked", False)))
        self._shape_size = (0, 0)
        self._resize_dir: str | None = None
        self._resize_start: dict[str, int] | None = None
        self._moving = False
        self._interactive: set[tk.Widget] = set()
        self._min_width = MIN_WIDTH
        self._min_height = MIN_HEIGHT
        self._update_dialog: ThemedDialog | None = None
        self._download_progress = 0
        self._downloading = False

        self._configure_styles()
        self._build_ui()
        self._apply_content_minimum()
        self._menu_window: tk.Toplevel | None = None
        self._bind_drag(self.root)
        self._bind_context_menu(self.root)
        self.root.bind("<Configure>", self._on_configure)
        self.root.bind_all("<Button-1>", self._dismiss_menu_if_outside, add="+")
        self.root.bind_all("<Escape>", lambda _event: self._dismiss_menu(), add="+")

        self._hardware_refresh_ms = int(self.config["hardware_refresh_seconds"] * 1000)

        self.root.after(200, self._refresh_hardware)
        self.root.after(200, self._poll_results)
        self._tick_clock()

        if self.config.get("auto_check_updates", True) and self._update_url:
            self.root.after(3000, lambda: self._check_updates(announce=False))

    @property
    def _hardware_unit(self) -> str:
        return str(self.config.get("temperature_unit", "celsius"))

    @property
    def _update_url(self) -> str:
        return str(self.config.get("update_url", "")).strip()

    @property
    def _date_pattern(self) -> str:
        day_first = str(self.config.get("date_format", "mdy")).lower() in DAY_FIRST_ALIASES
        return "%d/%m/%y" if day_first else "%m/%d/%y"

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(
            "DarkRed.TLabel",
            background=theme.BACKGROUND,
            foreground=theme.TEXT,
            font=theme.FONT_BODY,
        )
        style.configure(
            "DarkRedMuted.TLabel",
            background=theme.BACKGROUND,
            foreground=theme.TEXT_MUTED,
            font=theme.FONT_SMALL,
        )
        style.configure(
            "DarkRedSection.TLabel",
            background=theme.BACKGROUND,
            foreground=theme.TEXT_BRIGHT,
            font=theme.FONT_SECTION,
        )

    def _label(self, parent: tk.Widget, text: str, style: str = "DarkRed.TLabel") -> ttk.Label:
        return ttk.Label(parent, text=text, style=style)

    def _clock_digit(self, parent: tk.Widget, font: tkfont.Font) -> tk.Label:
        return tk.Label(
            parent,
            text="--",
            bg=theme.BACKGROUND,
            fg=theme.TEXT_BRIGHT,
            font=font,
            bd=0,
            borderwidth=0,
            padx=0,
            pady=0,
            relief="flat",
            highlightthickness=0,
            highlightbackground=theme.BACKGROUND,
        )

    def _clickable(self, parent: tk.Widget, text: str, command) -> tk.Label:
        """A muted label that toggles a setting; excluded from drag/resize handling."""
        label = tk.Label(
            parent,
            text=text,
            bg=theme.BACKGROUND,
            fg=theme.TEXT_MUTED,
            font=theme.FONT_SMALL,
            cursor="hand2",
        )
        label.bind("<Button-1>", lambda _event: command())
        self._interactive.add(label)
        return label

    def _build_ui(self) -> None:
        self.canvas = tk.Canvas(
            self.root,
            bg=theme.BACKGROUND,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.place(x=0, y=0, relwidth=1, relheight=1)

        # Keep content inside the rounded clip so the border cannot cut glyphs.
        inset = max(18, theme.CORNER_RADIUS)
        self._content_inset = inset
        frame = self.content = tk.Frame(self.root, bg=theme.BACKGROUND)
        frame.place(
            x=inset,
            y=inset,
            relwidth=1,
            relheight=1,
            width=-inset * 2,
            height=-inset * 2,
        )
        frame.lift()

        header = tk.Frame(frame, bg=theme.BACKGROUND)
        header.pack(anchor="w", fill="x", pady=(6, 8))

        clock_font = tkfont.Font(
            root=self.root,
            family=theme.FONT_FAMILY,
            size=theme.SIZE_TIME,
            weight="bold",
        )
        extra_leading = max(
            0,
            clock_font.metrics("linespace")
            - clock_font.metrics("ascent")
            - clock_font.metrics("descent"),
        )
        # Pull the rows together by the unused leading only — not into the glyphs.
        tighten = extra_leading + max(
            0, int(clock_font.metrics("linespace") * theme.CLOCK_TIGHTEN)
        )

        clock = tk.Frame(header, bg=theme.BACKGROUND)
        clock.pack(side="left")

        self.hour_label = self._clock_digit(clock, clock_font)
        self.minute_label = self._clock_digit(clock, clock_font)
        self.root.update_idletasks()

        digit_h = max(self.hour_label.winfo_reqheight(), 1)
        digit_w = max(
            self.hour_label.winfo_reqwidth(),
            self.minute_label.winfo_reqwidth(),
            clock_font.measure("88"),
            clock_font.measure("00"),
            1,
        )
        step = max(digit_h - tighten, digit_h // 2)
        clock.configure(width=digit_w, height=step + digit_h)
        clock.pack_propagate(False)
        self.hour_label.place(x=0, y=0)
        self.minute_label.place(x=0, y=step)

        date_block = tk.Frame(header, bg=theme.BACKGROUND)
        date_block.pack(side="left", padx=(16, 0))

        self.weekday_label = tk.Label(
            date_block,
            text="",
            bg=theme.BACKGROUND,
            fg=theme.TEXT,
            font=theme.FONT_WEEKDAY,
        )
        self.weekday_label.pack(anchor="w")

        self.date_label = self._clickable(date_block, "", self._toggle_date_format)
        self.date_label.configure(font=theme.FONT_BODY)
        self.date_label.pack(anchor="w", pady=(2, 0))

        hardware_header = tk.Frame(frame, bg=theme.BACKGROUND)
        hardware_header.pack(fill="x")

        self._label(hardware_header, "HARDWARE", "DarkRedSection.TLabel").pack(side="left")

        self.hardware_toggle = self._clickable(
            hardware_header,
            _unit_label(self._hardware_unit),
            self._toggle_hardware_unit,
        )
        self.hardware_toggle.pack(side="right")

        self.cpu_label = self._label(frame, "CPU  --")
        self.cpu_label.pack(anchor="w", pady=(2, 0))
        self.gpu_label = self._label(frame, "GPU  --")
        self.gpu_label.pack(anchor="w", pady=(2, 0))
        self.root.after_idle(self._refresh_shape)

    def _apply_content_minimum(self) -> None:
        """Size the floor to the real layout so no row can be clipped."""
        self.root.update_idletasks()
        padding = self._content_inset * 2
        self._min_width = max(MIN_WIDTH, self.content.winfo_reqwidth() + padding)
        self._min_height = max(MIN_HEIGHT, self.content.winfo_reqheight() + padding)

        width = max(int(self.config["window_width"]), self._min_width)
        # Hug the content vertically until the user resizes the window themselves.
        if bool(self.config.get("auto_height", True)):
            height = self._min_height
        else:
            height = max(int(self.config["window_height"]), self._min_height)

        if (width, height) != (
            int(self.config["window_width"]),
            int(self.config["window_height"]),
        ):
            self.root.geometry(
                f"{width}x{height}"
                f"+{int(self.config['window_x'])}+{int(self.config['window_y'])}"
            )
            self.config["window_width"] = width
            self.config["window_height"] = height
            save_config(self.config)

    def _on_configure(self, event: tk.Event) -> None:
        if event.widget is not self.root:
            return
        self._refresh_shape()

    def _refresh_shape(self) -> None:
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        if width < 2 or height < 2:
            return

        size = (width, height)
        if size != self._shape_size:
            self._shape_size = size
            draw_rounded_panel(
                self.canvas,
                width,
                height,
                theme.CORNER_RADIUS,
                theme.BACKGROUND,
                theme.BORDER,
                theme.BORDER_WIDTH,
            )
            apply_rounded_region(self.root, theme.CORNER_RADIUS)
            self.content.lift()

    def _toggle_hardware_unit(self) -> None:
        self.config["temperature_unit"] = _flip_unit(self._hardware_unit)
        save_config(self.config)
        self.hardware_toggle.config(text=_unit_label(self._hardware_unit))
        self._render_hardware()

    def _toggle_date_format(self) -> None:
        day_first = str(self.config.get("date_format", "mdy")).lower() in DAY_FIRST_ALIASES
        self.config["date_format"] = "mdy" if day_first else "dmy"
        save_config(self.config)
        self._tick_clock(reschedule=False)

    def _bind_drag(self, widget: tk.Widget) -> None:
        widget.bind("<Button-1>", self._start_pointer, add="+")
        widget.bind("<B1-Motion>", self._on_pointer_drag, add="+")
        widget.bind("<ButtonRelease-1>", self._end_pointer, add="+")
        widget.bind("<Motion>", self._on_pointer_hover, add="+")

        for child in widget.winfo_children():
            if child in self._interactive:
                continue
            self._bind_drag(child)

    def _resize_zone(self, event: tk.Event) -> str | None:
        if self._size_locked.get() or event.widget in self._interactive:
            return None

        x = event.x_root - self.root.winfo_x()
        y = event.y_root - self.root.winfo_y()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        edge = RESIZE_EDGE

        left = x <= edge
        right = x >= width - edge
        top = y <= edge
        bottom = y >= height - edge

        if top and left:
            return "nw"
        if top and right:
            return "ne"
        if bottom and left:
            return "sw"
        if bottom and right:
            return "se"
        if left:
            return "w"
        if right:
            return "e"
        if top:
            return "n"
        if bottom:
            return "s"
        return None

    def _set_hover_cursor(self, widget: tk.Widget, zone: str | None) -> None:
        if widget in self._interactive:
            return
        widget.configure(cursor=RESIZE_CURSORS.get(zone, ""))

    def _on_pointer_hover(self, event: tk.Event) -> None:
        if self._resize_dir or self._moving:
            return
        self._set_hover_cursor(event.widget, self._resize_zone(event))

    def _start_pointer(self, event: tk.Event) -> None:
        if event.widget in self._interactive:
            return

        zone = self._resize_zone(event)
        if zone:
            self._resize_dir = zone
            self._moving = False
            self._resize_start = {
                "x": self.root.winfo_x(),
                "y": self.root.winfo_y(),
                "w": self.root.winfo_width(),
                "h": self.root.winfo_height(),
                "mx": event.x_root,
                "my": event.y_root,
            }
            return

        if self._locked.get():
            return

        self._resize_dir = None
        self._moving = True
        self._drag_offset_x = event.x_root - self.root.winfo_x()
        self._drag_offset_y = event.y_root - self.root.winfo_y()

    def _apply_resize(self, event: tk.Event) -> None:
        start = self._resize_start
        direction = self._resize_dir
        if start is None or not direction:
            return

        dx = event.x_root - start["mx"]
        dy = event.y_root - start["my"]
        x, y, width, height = start["x"], start["y"], start["w"], start["h"]

        if "e" in direction:
            width = max(self._min_width, start["w"] + dx)
        if "s" in direction:
            height = max(self._min_height, start["h"] + dy)
        if "w" in direction:
            width = max(self._min_width, start["w"] - dx)
            x = start["x"] + start["w"] - width
        if "n" in direction:
            height = max(self._min_height, start["h"] - dy)
            y = start["y"] + start["h"] - height

        self.root.geometry(f"{width}x{height}+{x}+{y}")

    def _on_pointer_drag(self, event: tk.Event) -> None:
        if event.widget in self._interactive:
            return
        if self._resize_dir:
            self._apply_resize(event)
            return
        if not self._moving or self._locked.get():
            return
        x = event.x_root - self._drag_offset_x
        y = event.y_root - self._drag_offset_y
        self.root.geometry(f"+{x}+{y}")

    def _end_pointer(self, event: tk.Event) -> None:
        if event.widget in self._interactive:
            return
        resized = self._resize_dir is not None
        moved = self._moving
        self._resize_dir = None
        self._resize_start = None
        self._moving = False
        if resized or moved:
            self._save_geometry(resized=resized)

    def _save_geometry(self, resized: bool = False) -> None:
        if resized:
            self.config["auto_height"] = False
        self.config["window_x"] = self.root.winfo_x()
        self.config["window_y"] = self.root.winfo_y()
        self.config["window_width"] = self.root.winfo_width()
        self.config["window_height"] = self.root.winfo_height()
        save_config(self.config)

    def _bind_context_menu(self, widget: tk.Widget) -> None:
        widget.bind("<Button-3>", self._show_context_menu, add="+")
        for child in widget.winfo_children():
            self._bind_context_menu(child)

    def _show_context_menu(self, event: tk.Event) -> None:
        # Native tk.Menu popups leave an HWND behind on Windows when a
        # frameless always-on-top window is destroyed from the menu callback.
        self._dismiss_menu()
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.configure(bg=theme.BORDER)

        inner = tk.Frame(win, bg=theme.BACKGROUND)
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        def add_item(
            text: str,
            command=None,
            *,
            disabled: bool = False,
            checked: bool | None = None,
        ) -> None:
            prefix = ""
            if checked is True:
                prefix = "✓  "
            elif checked is False:
                prefix = "    "
            row = tk.Label(
                inner,
                text=prefix + text,
                bg=theme.BACKGROUND,
                fg=theme.TEXT_MUTED if disabled else theme.TEXT,
                font=theme.FONT_BODY,
                anchor="w",
                padx=12,
                pady=4,
                cursor="" if disabled else "hand2",
            )
            row.pack(fill="x")
            if disabled:
                return

            def on_enter(_event, widget=row) -> None:
                widget.configure(bg=theme.ACCENT, fg=theme.TEXT_BRIGHT)

            def on_leave(_event, widget=row) -> None:
                widget.configure(bg=theme.BACKGROUND, fg=theme.TEXT)

            def on_click(_event, action=command) -> None:
                self._dismiss_menu()
                if action is not None:
                    self.root.after_idle(action)

            row.bind("<Enter>", on_enter)
            row.bind("<Leave>", on_leave)
            row.bind("<Button-1>", on_click)

        def add_separator() -> None:
            tk.Frame(inner, bg=theme.BORDER, height=1).pack(fill="x", padx=10, pady=3)

        add_item("Hardware °C / °F", self._toggle_hardware_unit)
        add_item("Date MM/DD/YY / DD/MM/YY", self._toggle_date_format)
        add_separator()
        add_item(
            "Lock position",
            self._menu_toggle_lock,
            checked=bool(self._locked.get()),
        )
        add_item(
            "Lock size",
            self._menu_toggle_size_lock,
            checked=bool(self._size_locked.get()),
        )
        add_item("Toggle always on top", self._toggle_always_on_top)
        add_separator()
        add_item("Check for updates...", self._check_updates)
        add_item(f"Version {get_version()}", disabled=True)
        add_separator()
        add_item("Exit", self._exit_app)

        win.update_idletasks()
        width = win.winfo_reqwidth()
        height = win.winfo_reqheight()
        x = min(max(0, event.x_root), win.winfo_screenwidth() - width)
        y = min(max(0, event.y_root), win.winfo_screenheight() - height)
        win.geometry(f"+{x}+{y}")
        try:
            win.grab_set()
            win.focus_force()
        except tk.TclError:
            pass
        self._menu_window = win

    def _dismiss_menu_if_outside(self, event: tk.Event) -> None:
        win = self._menu_window
        if win is None:
            return
        try:
            inside = (
                win.winfo_rootx() <= event.x_root < win.winfo_rootx() + win.winfo_width()
                and win.winfo_rooty() <= event.y_root < win.winfo_rooty() + win.winfo_height()
            )
        except tk.TclError:
            self._dismiss_menu()
            return
        if not inside:
            self._dismiss_menu()

    def _dismiss_menu(self) -> None:
        win = self._menu_window
        self._menu_window = None
        if win is None:
            return
        try:
            win.grab_release()
        except tk.TclError:
            pass
        try:
            win.destroy()
        except tk.TclError:
            pass

    def _menu_toggle_lock(self) -> None:
        self._locked.set(not self._locked.get())
        self._toggle_lock()

    def _menu_toggle_size_lock(self) -> None:
        self._size_locked.set(not self._size_locked.get())
        self._toggle_size_lock()

    def _exit_app(self) -> None:
        self._dismiss_menu()
        self._close_update_dialog()
        self.root.after_idle(self._destroy_app)

    def _destroy_app(self) -> None:
        self._dismiss_menu()
        self._close_update_dialog()
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def _toggle_lock(self) -> None:
        self.config["locked"] = self._locked.get()
        self._save_geometry()

    def _toggle_size_lock(self) -> None:
        self.config["size_locked"] = self._size_locked.get()
        self._save_geometry()

    def _toggle_always_on_top(self) -> None:
        current = bool(self.root.attributes("-topmost"))
        new_value = not current
        self.root.attributes("-topmost", new_value)
        self.config["always_on_top"] = new_value
        save_config(self.config)

    def _tick_clock(self, reschedule: bool = True) -> None:
        now = datetime.now()
        self.hour_label.config(text=now.strftime("%H"))
        self.minute_label.config(text=now.strftime("%M"))
        self.weekday_label.config(text=now.strftime("%A"))
        self.date_label.config(text=now.strftime(self._date_pattern))
        if reschedule:
            self.root.after(1000, self._tick_clock)

    def _run_in_background(self, kind: str, work) -> None:
        """Collect data off the UI thread; results are drained by _poll_results."""

        def worker() -> None:
            try:
                self._results.put((kind, work()))
            except Exception:
                self._results.put((kind, None))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_results(self) -> None:
        while True:
            try:
                kind, payload = self._results.get_nowait()
            except queue.Empty:
                break

            if payload is None:
                continue
            if kind == "hardware":
                self._hardware_snapshot = payload
                self._render_hardware()
            elif kind == "update":
                self._handle_update_result(payload)

        self.root.after(250, self._poll_results)

    def _close_update_dialog(self) -> None:
        if self._update_dialog is not None:
            self._update_dialog.close()
            self._update_dialog = None

    def _show_update_dialog(self, title: str, message: str, buttons) -> None:
        self._close_update_dialog()
        dialog = ThemedDialog(self.root, title, message)
        for text, command, primary in buttons:
            dialog.add_button(text, command, primary=primary)
        dialog.show()
        self._update_dialog = dialog

    def _check_updates(self, announce: bool = True) -> None:
        if self._update_dialog is not None and not self._update_dialog.closed:
            return

        url = self._update_url
        if not url:
            if announce:
                self._show_update_dialog(
                    "Updates",
                    "No update source is configured.\n"
                    "Set 'update_url' in config.json to a release manifest "
                    "or a GitHub releases API URL.",
                    [("Close", self._close_update_dialog, False)],
                )
            return

        if announce:
            self._show_update_dialog(
                "Updates",
                f"Checking for updates...\nInstalled version {get_version()}",
                [],
            )

        self._run_in_background("update", lambda: self._do_check(url, announce))

    def _do_check(self, url: str, announce: bool) -> dict:
        try:
            return {"stage": "check", "info": check_for_update(url), "announce": announce}
        except UpdateError as error:
            return {"stage": "check", "error": str(error), "announce": announce}
        except Exception as error:  # never leave the dialog hanging
            return {"stage": "check", "error": str(error), "announce": announce}

    def _do_download(self, info: UpdateInfo) -> dict:
        try:
            path = download_installer(info, on_progress=self._set_download_progress)
            return {"stage": "download", "path": path}
        except UpdateError as error:
            return {"stage": "download", "error": str(error)}
        except Exception as error:
            return {"stage": "download", "error": str(error)}

    def _set_download_progress(self, percent: int) -> None:
        """Called from the download thread; the UI reads it on a timer."""
        self._download_progress = percent

    def _start_download(self, info: UpdateInfo) -> None:
        self._download_progress = 0
        self._downloading = True
        self._show_update_dialog("Updating", "Downloading... 0%", [])
        self._run_in_background("update", lambda: self._do_download(info))
        self.root.after(300, self._tick_download_progress)

    def _tick_download_progress(self) -> None:
        if not self._downloading or self._update_dialog is None:
            return
        self._update_dialog.set_message(f"Downloading... {self._download_progress}%")
        self.root.after(300, self._tick_download_progress)

    def _handle_update_result(self, payload: dict) -> None:
        stage = payload.get("stage")
        error = payload.get("error")

        if stage == "check":
            announce = bool(payload.get("announce", True))
            if error:
                if announce:
                    self._show_update_dialog(
                        "Updates", error, [("Close", self._close_update_dialog, False)]
                    )
                return

            info = payload.get("info")
            if info is None:
                if announce:
                    self._show_update_dialog(
                        "Updates",
                        f"You are on the latest version ({get_version()}).",
                        [("Close", self._close_update_dialog, False)],
                    )
                return

            notes = f"\n\n{info.notes[:280]}" if info.notes else ""
            self._show_update_dialog(
                "Update available",
                f"Version {info.version} is available.\n"
                f"Installed version {get_version()}.{notes}",
                [
                    ("Later", self._close_update_dialog, False),
                    ("Update now", lambda: self._start_download(info), True),
                ],
            )
            return

        if stage == "download":
            self._downloading = False
            if error:
                self._show_update_dialog(
                    "Update failed", error, [("Close", self._close_update_dialog, False)]
                )
                return

            self._install_update(payload["path"])

    def _install_update(self, installer) -> None:
        if self._update_dialog is not None:
            self._update_dialog.set_message("Installing... the widget will restart.")
        try:
            launch_installer(installer)
        except UpdateError as error:
            self._show_update_dialog(
                "Update failed", str(error), [("Close", self._close_update_dialog, False)]
            )
            return

        self.root.after(800, self._destroy_app)

    def _render_hardware(self) -> None:
        snapshot = self._hardware_snapshot
        if snapshot is None:
            return

        unit = self._hardware_unit
        self.cpu_label.config(text=f"CPU  {format_temp(snapshot.cpu_c, unit)}")
        self.gpu_label.config(text=f"GPU  {format_temp(snapshot.gpu_c, unit)}")

    def _refresh_hardware(self) -> None:
        self._run_in_background("hardware", fetch_hardware)
        self.root.after(self._hardware_refresh_ms, self._refresh_hardware)

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    InfoApp().run()


if __name__ == "__main__":
    main()
