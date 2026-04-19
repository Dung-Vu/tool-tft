import pyautogui
import time

print("Test mouse move - simple")
print(f"Current: {pyautogui.position()}")

print("Moving to shop slot 1 (775, 988) in 2 seconds...")
time.sleep(2)

pyautogui.moveTo(775, 988, duration=0.3)
print(f"New: {pyautogui.position()}")

print("Clicking...")
pyautogui.click()

print("Moving back in 1 second...")
time.sleep(1)
pyautogui.moveTo(500, 500, duration=0.3)

print("DONE!")
