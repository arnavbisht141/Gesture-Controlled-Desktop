import pyautogui
import time
import os
import subprocess
import webbrowser

class ActionExecutor:

    def __init__(self, mapping_manager):
        self.mapping_manager = mapping_manager

    def execute(self, gesture_name):

        action = self.mapping_manager.get_action(gesture_name)

        if not action:
            return

        # ================= MEDIA =================
        if action == "pause_play":
            pyautogui.press("playpause")

        elif action == "volume_up":
            pyautogui.press("volumeup")

        elif action == "volume_down":
            pyautogui.press("volumedown")

        elif action == "next_track":
            pyautogui.press("nexttrack")

        elif action == "previous_track":
            pyautogui.press("prevtrack")

        # ================= WINDOW CONTROL =================
        elif action == "alt_tab":
            pyautogui.hotkey("ctrl", "tab")

        elif action == "minimize_window":
            pyautogui.hotkey("win", "down")

        elif action == "maximize_window":
            pyautogui.hotkey("win", "up")

        elif action == "close_window":
            pyautogui.hotkey("alt", "f4")

        elif action == "snap_left":
            pyautogui.hotkey("win", "left")

        elif action == "snap_right":
            pyautogui.hotkey("win", "right")

        # ================= TAB CONTROL =================
        elif action == "new_tab":
            pyautogui.hotkey("ctrl", "t")

        elif action == "close_tab":
            pyautogui.hotkey("ctrl", "w")

        elif action == "next_tab":
            pyautogui.hotkey("ctrl", "tab")

        elif action == "previous_tab":
            pyautogui.hotkey("ctrl", "shift", "tab")

        # ================= MOUSE =================
        elif action == "mouse_left_click":
            pyautogui.click()

        elif action == "mouse_right_click":
            pyautogui.rightClick()

        elif action == "mouse_double_click":
            pyautogui.doubleClick()

        elif action == "scroll_up":
            pyautogui.scroll(500)

        elif action == "scroll_down":
            pyautogui.scroll(-500)

        # ================= SYSTEM =================
        elif action == "lock_screen":
            pyautogui.hotkey("win", "l")

        elif action == "open_task_manager":
            pyautogui.hotkey("ctrl", "shift", "esc")

        elif action == "screenshot":
            screenshot = pyautogui.screenshot()
            screenshot.save("gesture_screenshot.png")

        elif action == "open_explorer":
            subprocess.Popen("explorer")

        elif action == "open_browser":
            webbrowser.open("https://www.google.com")




# import pyautogui
# import time


# class ActionExecutor:

#     def __init__(self, mapping_manager):
#         self.mapping_manager = mapping_manager

#     def execute(self, gesture_name):

#         action = self.mapping_manager.get_action(gesture_name)

#         if not action:
#             return

#         if action == "alt_tab":
#             pyautogui.hotkey("alt", "tab")

#         elif action == "pause_play":
#             pyautogui.press("playpause")

#         elif action == "volume_up":
#             pyautogui.press("volumeup")

#         elif action == "volume_down":
#             pyautogui.press("volumedown")

#         elif action == "next_track":
#             pyautogui.press("nexttrack")

#         elif action == "previous_track":
#             pyautogui.press("prevtrack")

#         # Extendable
