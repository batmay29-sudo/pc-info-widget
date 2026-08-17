"""Round the widget window and draw a thin themed border."""

from __future__ import annotations

import ctypes
import tkinter as tk


def _toplevel_hwnd(widget: tk.Misc) -> int:
    hwnd = int(widget.winfo_id())
    parent = ctypes.windll.user32.GetParent(hwnd)
    return parent or hwnd


def apply_rounded_region(widget: tk.Misc, radius: int) -> None:
    """Clip the HWND to a rounded rectangle so square corners don't show."""
    widget.update_idletasks()
    width = max(widget.winfo_width(), 1)
    height = max(widget.winfo_height(), 1)
    diameter = max(radius * 2, 2)
    region = ctypes.windll.gdi32.CreateRoundRectRgn(
        0,
        0,
        width + 1,
        height + 1,
        diameter,
        diameter,
    )
    ctypes.windll.user32.SetWindowRgn(_toplevel_hwnd(widget), region, True)


def draw_rounded_panel(
    canvas: tk.Canvas,
    width: int,
    height: int,
    radius: int,
    fill: str,
    outline: str,
    border_width: int,
) -> None:
    """Draw a solid rounded rectangle outline using arcs and straight edges.

    The stroke is inset so SetWindowRgn does not clip the right/bottom edges.
    """
    canvas.delete("shape")
    canvas.configure(bg=fill)

    stroke = max(int(border_width), 1)
    # Extra pixel because GDI regions are exclusive on the right and bottom,
    # and a 1px stroke centered on the clip edge disappears.
    inset = stroke + 1
    x1 = inset
    y1 = inset
    x2 = width - inset
    y2 = height - inset
    if x2 - x1 < 4 or y2 - y1 < 4:
        return

    r = min(radius, (x2 - x1) / 2, (y2 - y1) / 2)
    arc_style = {"outline": outline, "width": stroke, "tags": "shape"}
    line_style = {"fill": outline, "width": stroke, "tags": "shape"}

    canvas.create_arc(
        x1, y1, x1 + 2 * r, y1 + 2 * r,
        start=90, extent=90, style=tk.ARC, **arc_style,
    )
    canvas.create_arc(
        x2 - 2 * r, y1, x2, y1 + 2 * r,
        start=0, extent=90, style=tk.ARC, **arc_style,
    )
    canvas.create_arc(
        x2 - 2 * r, y2 - 2 * r, x2, y2,
        start=270, extent=90, style=tk.ARC, **arc_style,
    )
    canvas.create_arc(
        x1, y2 - 2 * r, x1 + 2 * r, y2,
        start=180, extent=90, style=tk.ARC, **arc_style,
    )
    canvas.create_line(x1 + r, y1, x2 - r, y1, **line_style)
    canvas.create_line(x2, y1 + r, x2, y2 - r, **line_style)
    canvas.create_line(x2 - r, y2, x1 + r, y2, **line_style)
    canvas.create_line(x1, y2 - r, x1, y1 + r, **line_style)
