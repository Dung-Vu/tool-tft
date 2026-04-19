import pyautogui
import time

print("Test pyautogui click")
print(f"Current position: {pyautogui.position()}")
time.sleep(2)
print("Moving to (775, 988)...")
pyautogui.moveTo(775, 988, duration=0.3)
time.sleep(0.5)
print(f"New position: {pyautogui.position()}")
print("Clicking...")
pyautogui.click()
time.sleep(0.5)
print("DONE!")
