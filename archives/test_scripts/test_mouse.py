"""Test mouse move with SendInput directly"""
import ctypes
import ctypes.wintypes
import time

# Constants
INPUT_MOUSE = 0
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000

SCREEN_W = 65535
SCREEN_H = 65535

class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]

class InputUnion(ctypes.Union):
    _fields_ = [("mi", MouseInput)]

class Input(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("union", InputUnion)]

def pixel_to_absolute(x, y):
    screen_w = ctypes.windll.user32.GetSystemMetrics(0)
    screen_h = ctypes.windll.user32.GetSystemMetrics(1)
    return int(x * SCREEN_W / screen_w), int(y * SCREEN_H / screen_h)

def get_cursor_pos():
    point = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return (point.x, point.y)

def move_to(x, y):
    abs_x, abs_y = pixel_to_absolute(x, y)
    inp = Input()
    inp.type = INPUT_MOUSE
    inp.union.mi = MouseInput()
    inp.union.mi.dx = abs_x
    inp.union.mi.dy = abs_y
    inp.union.mi.dwFlags = MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))

# Test
print(f"Current position: {get_cursor_pos()}")
print("Moving to (775, 988) in 2 seconds...")
time.sleep(2)
print("Moving now!")
move_to(775, 988)
time.sleep(0.5)
print(f"New position: {get_cursor_pos()}")
