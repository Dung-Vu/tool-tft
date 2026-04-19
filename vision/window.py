"""
TFT Bot Vision - Window and System Utilities

Functions for detecting and interacting with the TFT/League game window.
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes


def get_foreground_window_title() -> str:
    """Return the current foreground window title on Windows."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""

        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""

        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value.strip()
    except Exception:
        return ""


def get_foreground_window_rect() -> tuple[int, int, int, int] | None:
    """Return the current foreground window rect on Windows as (left, top, width, height)."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None

        rect = ctypes.wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None

        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        if width <= 0 or height <= 0:
            return None
        return (int(rect.left), int(rect.top), width, height)
    except Exception:
        return None


def is_probable_tft_window(window_title: str) -> bool:
    """Best-effort check for a foreground TFT/League game window."""
    title = (window_title or "").strip().lower()
    if not title:
        return False
    return any(
        token in title
        for token in (
            "league of legends",
            "teamfight tactics",
            "riot games",
        )
    )


# Module public API
__all__ = [
    "get_foreground_window_title",
    "get_foreground_window_rect",
    "is_probable_tft_window",
]