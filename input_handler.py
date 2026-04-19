"""
TFT Bot — Hardened Input Handler (V3)

Anti-detection features:
1. ctypes SendInput instead of pyautogui (removes library signature)
2. Bézier curve mouse movement (natural trajectories)
3. Fitts's Law timing (distance-proportional speed)
4. Micro-jitter and variance (human-like imperfection)
5. Session limiter (auto-break after N games)
6. Occasional miss-clicks (2% chance)

Resolution: 1920x1080 (Borderless Windowed)

!! EDUCATIONAL PURPOSE ONLY — USE SMURF ACCOUNT !!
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
# Bézier Curve Mouse Movement
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _bezier_point(t: float, p0: tuple, p1: tuple, p2: tuple, p3: tuple) -> tuple:
    """Calculate a point on a cubic Bézier curve at parameter t."""
    u = 1 - t
    tt = t * t
    uu = u * u
    uuu = uu * u
    ttt = tt * t

    x = uuu * p0[0] + 3 * uu * t * p1[0] + 3 * u * tt * p2[0] + ttt * p3[0]
    y = uuu * p0[1] + 3 * uu * t * p1[1] + 3 * u * tt * p2[1] + ttt * p3[1]
    return (x, y)


def _generate_bezier_path(start: tuple, end: tuple, steps: int = 20) -> list[tuple]:
    """
    Generate a human-like mouse path using cubic Bézier curve.
    Control points are randomized to create natural arcs.
    """
    sx, sy = start
    ex, ey = end
    dist = math.sqrt((ex - sx) ** 2 + (ey - sy) ** 2)

    # Random control points — offset from straight line
    offset_range = max(30, int(dist * 0.3))

    # First control point: biased towards start
    cp1 = (
        sx + (ex - sx) * random.uniform(0.2, 0.4) + random.randint(-offset_range, offset_range),
        sy + (ey - sy) * random.uniform(0.2, 0.4) + random.randint(-offset_range, offset_range),
    )
    # Second control point: biased towards end
    cp2 = (
        sx + (ex - sx) * random.uniform(0.6, 0.8) + random.randint(-offset_range // 2, offset_range // 2),
        sy + (ey - sy) * random.uniform(0.6, 0.8) + random.randint(-offset_range // 2, offset_range // 2),
    )

    path = []
    for i in range(steps + 1):
        t = i / steps
        # Ease-in-out: slow start, fast middle, slow end
        t = t * t * (3 - 2 * t)  # Smoothstep easing

        point = _bezier_point(t, (sx, sy), cp1, cp2, (ex, ey))

        # Add micro-jitter (±1-2px random noise)
        jx = random.gauss(0, 1.2)
        jy = random.gauss(0, 1.2)
        path.append((int(point[0] + jx), int(point[1] + jy)))

    return path


def _pixel_to_absolute(x: int, y: int) -> tuple[int, int]:
    """Convert pixel coords to SendInput absolute coords (0-65535)."""
    screen_w = ctypes.windll.user32.GetSystemMetrics(0)
    screen_h = ctypes.windll.user32.GetSystemMetrics(1)
    abs_x = int(x * SCREEN_W / screen_w)
    abs_y = int(y * SCREEN_H / screen_h)
    return abs_x, abs_y


def _get_cursor_pos() -> tuple[int, int]:
    """Get current cursor position."""
    point = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return (point.x, point.y)


def _fitts_duration(distance: float, target_size: float = 40) -> float:
    """
    Calculate movement duration using Fitts's Law.
    Longer distance + smaller target = more time.
    """
    if distance < 10:
        return random.uniform(0.03, 0.08)

    # Fitts's Law: T = a + b * log2(D/W + 1)
    a = random.uniform(0.05, 0.1)
    b = random.uniform(0.08, 0.15)
    t = a + b * math.log2(distance / target_size + 1)

    # Add variance (±20%)
    t *= random.uniform(0.8, 1.2)

    return min(t, 0.8)  # Cap at 800ms max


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
# Human Delay with wide variance
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def _human_delay(min_ms: int = 80, max_ms: int = 300) -> None:
    """Random delay with ±30% additional variance and occasional long pause."""
    base = random.randint(min_ms, max_ms) / 1000.0

    # ±30% variance
    variance = base * random.uniform(-0.3, 0.3)
    delay = base + variance

    # 5% chance of a longer "thinking" pause (0.5-2s)
    if random.random() < 0.05:
        delay += random.uniform(0.5, 2.0)

    time.sleep(max(0.01, delay))


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Movement (Bézier + Fitts's Law)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def move_to(x: int, y: int) -> None:
    """Move mouse to (x, y) using Bézier curve with human-like timing."""
    _check_killswitch()
    if _should_skip_input(f"move_to ({x}, {y})"):
        return

    current = _get_cursor_pos()
    target_x = x + random.randint(-3, 3)
    target_y = y + random.randint(-3, 3)

    distance = math.sqrt((target_x - current[0])**2 + (target_y - current[1])**2)

    # Short distance: direct move
    if distance < 15:
        abs_x, abs_y = _pixel_to_absolute(target_x, target_y)
        inp = Input()
        inp.type = INPUT_MOUSE
        inp.union.mi = MouseInput()  # Initialize union to avoid undefined behavior
        inp.union.mi.dx = abs_x
        inp.union.mi.dy = abs_y
        inp.union.mi.dwFlags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE
        _send_input(inp)
        return

    # Generate Bézier path
    steps = max(10, int(distance / 15))
    steps = min(steps, 40)  # Cap steps
    path = _generate_bezier_path(current, (target_x, target_y), steps)

    # Calculate total duration using Fitts's Law
    total_duration = _fitts_duration(distance)
    step_delay = total_duration / len(path)

    for point in path:
        _check_killswitch()
        abs_x, abs_y = _pixel_to_absolute(point[0], point[1])
        inp = Input()
        inp.type = INPUT_MOUSE
        inp.union.mi = MouseInput()  # Initialize union to avoid undefined behavior
        inp.union.mi.dx = abs_x
        inp.union.mi.dy = abs_y
        inp.union.mi.dwFlags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE
        _send_input(inp)
        time.sleep(step_delay * random.uniform(0.7, 1.3))


def click(x: int, y: int) -> None:
    """Move to (x, y) with Bézier curve, then left-click."""
    _check_killswitch()
    global _action_count
    _action_count += 1
    if _should_skip_input(f"click ({x}, {y})"):
        return

    # 2% chance of slight miss-click then correction
    if random.random() < 0.02:
        miss_x = x + random.randint(-15, 15)
        miss_y = y + random.randint(-15, 15)
        move_to(miss_x, miss_y)
        _human_delay(50, 150)
        # "Oops" — move to correct position
        move_to(x, y)
        _human_delay(30, 80)
    else:
        move_to(x, y)
        _human_delay(30, 100)

    # Mouse down
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()  # Initialize union
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
    _send_input(inp)

    _human_delay(20, 60)

    # Mouse up
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()  # Initialize union
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
    _send_input(inp)

    _human_delay(50, 200)


def right_click(x: int, y: int) -> None:
    """Move to (x, y) then right-click."""
    _check_killswitch()
    if _should_skip_input(f"right_click ({x}, {y})"):
        return
    move_to(x, y)
    _human_delay(30, 100)

    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()  # Initialize union
    inp.union.mi.dwFlags = MOUSEEVENTF_RIGHTDOWN
    _send_input(inp)
    _human_delay(20, 60)

    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()  # Initialize union
    inp.union.mi.dwFlags = MOUSEEVENTF_RIGHTUP
    _send_input(inp)
    _human_delay(50, 150)


def drag(from_x: int, from_y: int, to_x: int, to_y: int) -> None:
    """Click-and-drag using Bézier curve movement."""
    _check_killswitch()
    if _should_skip_input(f"drag ({from_x}, {from_y}) -> ({to_x}, {to_y})"):
        return

    move_to(from_x, from_y)
    _human_delay(60, 150)

    # Mouse down
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()  # Initialize union
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
    _send_input(inp)
    _human_delay(40, 100)

    # Move to target with Bézier
    move_to(to_x, to_y)
    _human_delay(30, 80)

    # Mouse up
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()  # Initialize union
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
    _send_input(inp)

    _human_delay(100, 300)


def press_key(key: str) -> None:
    """Press a keyboard key using SendInput."""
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

    _human_delay(20, 80)

    # Key down
    inp = Input()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KeybdInput()  # Initialize union
    inp.union.ki.wVk = vk
    _send_input(inp)

    _human_delay(30, 80)

    # Key up
    inp = Input()
    inp.type = INPUT_KEYBOARD
    inp.union.ki = KeybdInput()  # Initialize union
    inp.union.ki.wVk = vk
    inp.union.ki.dwFlags = KEYEVENTF_KEYUP
    _send_input(inp)

    _human_delay(50, 150)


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
    _human_delay(30, 100)

    # Mouse down
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTDOWN
    _send_input(inp)

    # Hold for duration
    time.sleep(duration)

    # Mouse up
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dwFlags = MOUSEEVENTF_LEFTUP
    _send_input(inp)

    _human_delay(50, 150)


# Module public API
__all__ = [
    "set_dry_run",
    "is_dry_run",
    "get_action_log",
    "clear_action_log",
    "move_to",
    "click",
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
