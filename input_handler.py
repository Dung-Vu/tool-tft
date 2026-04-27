"""Win32 input helpers for TFT automation."""

from __future__ import annotations

import ctypes
import random
import time

import keyboard

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
KEYEVENTF_KEYUP = 0x0002
SCREEN_W = 65535
SCREEN_H = 65535
MAX_ACTION_LOG_ENTRIES = 200

_dry_run_enabled = False
_dry_run_verbose = True
_action_log: list[str] = []


class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class KeybdInput(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class InputUnion(ctypes.Union):
    _fields_ = [
        ("mi", MouseInput),
        ("ki", KeybdInput),
    ]


class Input(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_ulong),
        ("union", InputUnion),
    ]


def set_dry_run(enabled: bool, verbose: bool = True) -> None:
    global _dry_run_enabled, _dry_run_verbose
    _dry_run_enabled = bool(enabled)
    _dry_run_verbose = bool(verbose)


def is_dry_run() -> bool:
    return _dry_run_enabled


def get_action_log() -> list[str]:
    return list(_action_log)


def clear_action_log() -> None:
    _action_log.clear()


def _record_action(action: str) -> None:
    _action_log.append(action)
    if len(_action_log) > MAX_ACTION_LOG_ENTRIES:
        del _action_log[:-MAX_ACTION_LOG_ENTRIES]
    if _dry_run_verbose:
        print(f"    [DRY-RUN] {action}")


def _should_skip_input(action: str) -> bool:
    if not _dry_run_enabled:
        return False
    _record_action(action)
    return True


def _send_input(input_struct: Input) -> None:
    ctypes.windll.user32.SendInput(1, ctypes.byref(input_struct), ctypes.sizeof(Input))


def _pixel_to_absolute(x: int, y: int) -> tuple[int, int]:
    screen_w = ctypes.windll.user32.GetSystemMetrics(0)
    screen_h = ctypes.windll.user32.GetSystemMetrics(1)
    abs_x = int(x * SCREEN_W / screen_w)
    abs_y = int(y * SCREEN_H / screen_h)
    return abs_x, abs_y


def _set_cursor_pos(x: int, y: int) -> bool:
    return ctypes.windll.user32.SetCursorPos(x, y) != 0


def _check_killswitch() -> None:
    if keyboard.is_pressed("esc"):
        raise KeyboardInterrupt("Killswitch ESC pressed - aborting!")


def move_to(x: int, y: int) -> None:
    _check_killswitch()
    if _should_skip_input(f"move_to ({x}, {y})"):
        return

    target_x = x + random.randint(-1, 1)
    target_y = y + random.randint(-1, 1)
    if _set_cursor_pos(target_x, target_y):
        return

    abs_x, abs_y = _pixel_to_absolute(target_x, target_y)
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dx = abs_x
    inp.union.mi.dy = abs_y
    inp.union.mi.dwFlags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE
    _send_input(inp)


def _do_click(
    clicks: int = 1,
    interval: float = 0.2,
    post_delay: float = 0.03,
    hold_delay: float = 0.012,
) -> None:
    for index in range(clicks):
        inp = Input()
        inp.type = INPUT_MOUSE
        inp.union.mi = MouseInput()
        inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
        _send_input(inp)

        if hold_delay > 0:
            time.sleep(hold_delay)

        inp = Input()
        inp.type = INPUT_MOUSE
        inp.union.mi = MouseInput()
        inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
        _send_input(inp)

        if index < clicks - 1 and interval > 0:
            time.sleep(interval)

    if post_delay > 0:
        time.sleep(post_delay)


def click(
    x: int,
    y: int,
    clicks: int = 1,
    interval: float = 0.2,
    move_delay: float = 0.05,
    post_delay: float = 0.03,
    hold_delay: float = 0.012,
) -> None:
    _check_killswitch()
    if _should_skip_input(f"click ({x}, {y})"):
        return

    move_to(x, y)
    if move_delay > 0:
        time.sleep(move_delay)
    _do_click(clicks=clicks, interval=interval, post_delay=post_delay, hold_delay=hold_delay)


def fast_click(x: int, y: int) -> None:
    """Lowest-latency click path for confirmed shop buys."""
    click(x, y, move_delay=0.0, post_delay=0.0, hold_delay=0.004, interval=0.0)


def drag(from_x: int, from_y: int, to_x: int, to_y: int, duration: float = 0.3) -> None:
    _check_killswitch()
    if _should_skip_input(f"drag ({from_x}, {from_y}) -> ({to_x}, {to_y})"):
        return

    move_to(from_x, from_y)
    time.sleep(0.08)

    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
    _send_input(inp)
    time.sleep(0.05)

    steps = max(5, int(duration * 20))
    dx = (to_x - from_x) / steps
    dy = (to_y - from_y) / steps
    for index in range(steps):
        x = int(from_x + dx * (index + 1))
        y = int(from_y + dy * (index + 1))
        move_to(x, y)
        time.sleep(duration / steps)

    time.sleep(0.05)

    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
    _send_input(inp)
    time.sleep(0.1)


def press_key(
    key: str,
    pre_delay: float = 0.05,
    hold_delay: float = 0.05,
    post_delay: float = 0.1,
) -> None:
    _check_killswitch()
    vk_map = {
        "d": 0x44,
        "e": 0x45,
        "f": 0x46,
        "r": 0x52,
        "w": 0x57,
        "q": 0x51,
        "1": 0x31,
        "2": 0x32,
        "3": 0x33,
        "4": 0x34,
        "5": 0x35,
        "space": 0x20,
    }

    vk = vk_map.get(key.lower(), 0)
    if vk == 0:
        return
    if _should_skip_input(f"press_key {key.lower()}"):
        return

    if pre_delay > 0:
        time.sleep(pre_delay)

    inp = Input()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KeybdInput()
    inp.union.ki.wVk = vk
    _send_input(inp)
    if hold_delay > 0:
        time.sleep(hold_delay)

    inp = Input()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KeybdInput()
    inp.union.ki.wVk = vk
    inp.union.ki.dwFlags = KEYEVENTF_KEYUP
    _send_input(inp)
    if post_delay > 0:
        time.sleep(post_delay)


def buy_xp() -> None:
    press_key("f")


def refresh_shop() -> None:
    press_key("d", pre_delay=0.01, hold_delay=0.015, post_delay=0.02)


__all__ = [
    "set_dry_run",
    "is_dry_run",
    "get_action_log",
    "clear_action_log",
    "move_to",
    "click",
    "fast_click",
    "drag",
    "press_key",
    "buy_xp",
    "refresh_shop",
]
