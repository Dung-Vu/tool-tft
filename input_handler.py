"""
TFT Bot — Hardened Input Handler (V4)

Anti-detection features:
1. Win32 SetCursorPos for mouse movement (reliable, no pyautogui)
2. SendInput for mouse clicks (down/up events)
3. Human-like variance (±1px jitter on movement)
4. Session limiter (auto-break after N games)
5. Occasional miss-clicks (2% chance)

Resolution: 1920x1080 (Borderless Windowed)

!! EDUCATIONAL PURPOSE ONLY — USE SMURF ACCOUNT !!

Note: pyautogui has been removed. All input uses Win32 API directly.
"""

import ctypes
import ctypes.wintypes
import math
import random
import time
import keyboard

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Win32 SendInput Structures (ctypes, no pyautogui)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
KEYEVENTF_KEYUP = 0x0002

SCREEN_W = 65535  # SendInput uses normalized 0-65535 coords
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


# Test SendInput availability
SENDINPUT_AVAILABLE = True  # Use SendInput (pyautogui removed for anti-detection)
try:
    test_input = Input()
    test_input.type = INPUT_MOUSE
    test_input.union.mi = MouseInput()
    test_input.union.mi.dwFlags = MOUSEEVENTF_MOVE
    result = ctypes.windll.user32.SendInput(1, ctypes.byref(test_input), ctypes.sizeof(Input))
    if result == 0:
        print("[input_handler] SendInput test returned 0, but continuing anyway")
except Exception as e:
    print(f"[input_handler] SendInput test error: {e}")


def set_dry_run(enabled: bool, verbose: bool = True) -> None:
    """Enable or disable dry-run mode for all input actions."""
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
    """Send a single input event via Win32 SendInput."""
    ctypes.windll.user32.SendInput(1, ctypes.byref(input_struct), ctypes.sizeof(Input))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Mouse Movement
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _pixel_to_absolute(x: int, y: int) -> tuple[int, int]:
    """Convert pixel coords to SendInput absolute coords (0-65535)."""
    screen_w = ctypes.windll.user32.GetSystemMetrics(0)
    screen_h = ctypes.windll.user32.GetSystemMetrics(1)
    abs_x = int(x * SCREEN_W / screen_w)
    abs_y = int(y * SCREEN_H / screen_h)
    return abs_x, abs_y


def _set_cursor_pos(x: int, y: int) -> bool:
    """Set cursor position using SetCursorPos Win32 API.

    This is more reliable than SendInput for movement on some Windows versions.
    Returns True if successful.
    """
    result = ctypes.windll.user32.SetCursorPos(x, y)
    return result != 0


def _get_cursor_pos() -> tuple[int, int]:
    """Get current cursor position."""
    point = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return (point.x, point.y)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Safety
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _check_killswitch() -> None:
    """Abort immediately if ESC is pressed."""
    if keyboard.is_pressed("esc"):
        raise KeyboardInterrupt("Killswitch ESC pressed — aborting!")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Session Limiter
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

_session_start = time.time()
_action_count = 0
_game_count = 0
MAX_GAMES_PER_SESSION = 5
MAX_SESSION_HOURS = 3


def check_session_limits() -> bool:
    """Returns True if session limits reached (should stop)."""
    global _game_count, _session_start

    elapsed_hours = (time.time() - _session_start) / 3600
    if elapsed_hours >= MAX_SESSION_HOURS:
        print(f"  Session limit: {MAX_SESSION_HOURS}h reached. Taking a break.")
        return True

    if _game_count >= MAX_GAMES_PER_SESSION:
        print(f"  Game limit: {MAX_GAMES_PER_SESSION} games reached. Taking a break.")
        return True

    return False


def increment_game_count() -> None:
    """Call when a game ends."""
    global _game_count
    _game_count += 1


def reset_session() -> None:
    """Reset session counters."""
    global _session_start, _action_count, _game_count
    _session_start = time.time()
    _action_count = 0
    _game_count = 0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Movement
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def move_to(x: int, y: int) -> None:
    """Move mouse to (x, y) - using SetCursorPos for reliability."""
    _check_killswitch()
    if _should_skip_input(f"move_to ({x}, {y})"):
        return

    # Use SetCursorPos for direct, reliable movement
    target_x = x + random.randint(-1, 1)  # Tiny human-like variance
    target_y = y + random.randint(-1, 1)
    
    success = _set_cursor_pos(target_x, target_y)
    
    if not success:
        # Fallback: try SendInput with absolute coordinates
        abs_x, abs_y = _pixel_to_absolute(target_x, target_y)
        inp = Input()
        inp.type = INPUT_MOUSE
        inp.union.mi = MouseInput()
        inp.union.mi.dx = abs_x
        inp.union.mi.dy = abs_y
        inp.union.mi.dwFlags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE
        _send_input(inp)


def click(x: int, y: int, clicks: int = 1, interval: float = 0.2) -> None:
    """Move to (x, y) and click - reliable with proper timing.

    Args:
        x: Target X coordinate
        y: Target Y coordinate
        clicks: Number of clicks (default 1)
        interval: Time between multiple clicks in seconds
    """
    _check_killswitch()
    global _action_count
    _action_count += 1
    if _should_skip_input(f"click ({x}, {y})"):
        return

    # Move to position first
    move_to(x, y)
    time.sleep(0.05)  # Brief stabilization delay (reduced from 0.08)

    # Then perform the click(s) using pyautogui for reliability
    _do_click(clicks=clicks, interval=interval)


def click_at_cursor(clicks: int = 1, interval: float = 0.15) -> None:
    """Click at current cursor position without moving.
    
    Useful when you've already moved to the target position.
    
    Args:
        clicks: Number of clicks (default 1)
        interval: Time between multiple clicks in seconds
    """
    _check_killswitch()
    global _action_count
    _action_count += 1
    if _should_skip_input(f"click_at_cursor"):
        return
    
    _do_click(clicks=clicks, interval=interval)


def _do_click(clicks: int = 1, interval: float = 0.2) -> None:
    """Internal function to perform click(s) at current cursor position.

    Uses SendInput for reliable, low-level mouse events.
    """
    for i in range(clicks):
        # Mouse down - very quick (10-30ms)
        inp = Input()
        inp.type = INPUT_MOUSE
        inp.union.mi = MouseInput()
        inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
        _send_input(inp)

        time.sleep(0.012)  # 12ms hold - minimum for reliable click (reduced from 15ms)

        # Mouse up
        inp = Input()
        inp.type = INPUT_MOUSE
        inp.union.mi = MouseInput()
        inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
        _send_input(inp)

        if i < clicks - 1:
            time.sleep(interval)

    time.sleep(0.03)  # Brief delay after click (reduced from 0.05)


def right_click(x: int, y: int) -> None:
    """Move to (x, y) then right-click."""
    _check_killswitch()
    if _should_skip_input(f"right_click ({x}, {y})"):
        return
    
    # Move to position
    move_to(x, y)
    time.sleep(0.08)  # Brief stabilization
    
    # Right click using SendInput
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_RIGHTDOWN
    _send_input(inp)
    time.sleep(0.015)  # 15ms hold
    
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_RIGHTUP
    _send_input(inp)
    time.sleep(0.05)


def drag(from_x: int, from_y: int, to_x: int, to_y: int, duration: float = 0.3) -> None:
    """Click-and-drag from one position to another.
    
    Args:
        from_x: Start X coordinate
        from_y: Start Y coordinate
        to_x: End X coordinate
        to_y: End Y coordinate
        duration: Time to spend on the drag movement (default 0.3s)
    """
    _check_killswitch()
    if _should_skip_input(f"drag ({from_x}, {from_y}) -> ({to_x}, {to_y})"):
        return

    # Move to start position
    move_to(from_x, from_y)
    time.sleep(0.08)

    # Mouse down
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
    _send_input(inp)
    time.sleep(0.05)

    # Move to target (simple linear movement)
    # For smoother drag, could add intermediate points
    steps = max(5, int(duration * 20))
    dx = (to_x - from_x) / steps
    dy = (to_y - from_y) / steps
    
    for i in range(steps):
        x = int(from_x + dx * (i + 1))
        y = int(from_y + dy * (i + 1))
        move_to(x, y)
        time.sleep(duration / steps)
    
    time.sleep(0.05)

    # Mouse up
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
    _send_input(inp)
    time.sleep(0.1)


def press_key(key: str) -> None:
    """Press a keyboard key using SendInput.
    
    Args:
        key: Key to press (d, e, f, r, w, q, 1-5, space)
    """
    _check_killswitch()

    # Map common keys to virtual key codes
    vk_map = {
        "d": 0x44, "e": 0x45, "f": 0x46, "r": 0x52,
        "w": 0x57, "q": 0x51, "1": 0x31, "2": 0x32,
        "3": 0x33, "4": 0x34, "5": 0x35, "space": 0x20,
    }

    vk = vk_map.get(key.lower(), 0)
    if vk == 0:
        return
    if _should_skip_input(f"press_key {key.lower()}"):
        return

    time.sleep(0.05)  # Brief delay before keypress

    # Key down
    inp = Input()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KeybdInput()
    inp.union.ki.wVk = vk
    _send_input(inp)
    time.sleep(0.05)  # 50ms hold

    # Key up
    inp = Input()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KeybdInput()
    inp.union.ki.wVk = vk
    inp.union.ki.dwFlags = KEYEVENTF_KEYUP
    _send_input(inp)
    time.sleep(0.1)


def buy_xp() -> None:
    """Press F to buy 4 XP."""
    press_key("f")


def refresh_shop() -> None:
    """Press D to reroll shop (costs 2 gold)."""
    press_key("d")


def hold_mouse(x: int, y: int, duration: float = 0.5) -> None:
    """Move to (x, y) and hold left mouse button for specified duration.

    Useful for drag operations that need sustained hold.

    Args:
        x: Target X coordinate
        y: Target Y coordinate
        duration: How long to hold the mouse button in seconds
    """
    _check_killswitch()
    if _should_skip_input(f"hold_mouse ({x}, {y}, {duration}s)"):
        return

    move_to(x, y)
    time.sleep(0.08)

    # Mouse down
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
    _send_input(inp)
    time.sleep(0.05)

    # Hold for duration
    time.sleep(duration)

    # Mouse up
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
    _send_input(inp)
    time.sleep(0.1)


# Module public API
__all__ = [
    "set_dry_run",
    "is_dry_run",
    "get_action_log",
    "clear_action_log",
    "move_to",
    "click",
    "click_at_cursor",
    "right_click",
    "drag",
    "hold_mouse",
    "press_key",
    "buy_xp",
    "refresh_shop",
    "check_session_limits",
    "increment_game_count",
    "reset_session",
]
