import os
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MAPPING_FILE = os.path.join(BASE_DIR, "gesture_mappings.json")

DEFAULT_HOLD_TIME = 1.2


class MappingManager:

    def __init__(self):
        self.mapping = {}
        self._load()

    # -------------------------
    # Load mappings from file
    # -------------------------
    def _load(self):
        if os.path.exists(MAPPING_FILE):
            with open(MAPPING_FILE, "r") as f:
                self.mapping = json.load(f)
        else:
            self.mapping = {}

        # Upgrade old format automatically
        self._upgrade_legacy_format()

    # -------------------------
    # Save mappings
    # -------------------------
    def _save(self):
        with open(MAPPING_FILE, "w") as f:
            json.dump(self.mapping, f, indent=4)

    # -------------------------
    # Upgrade old string format
    # -------------------------
    def _upgrade_legacy_format(self):
        updated = False

        for gesture, value in list(self.mapping.items()):
            if isinstance(value, str):
                self.mapping[gesture] = {
                    "action": value,
                    "hold_time": DEFAULT_HOLD_TIME
                }
                updated = True

        if updated:
            self._save()

    # -------------------------
    # Public API
    # -------------------------
    def set_action(self, gesture_name, action_name):
        if gesture_name not in self.mapping:
            self.mapping[gesture_name] = {
                "action": action_name,
                "hold_time": DEFAULT_HOLD_TIME
            }
        else:
            self.mapping[gesture_name]["action"] = action_name

        self._save()

    def set_hold_time(self, gesture_name, hold_time):
        if gesture_name not in self.mapping:
            self.mapping[gesture_name] = {
                "action": "",
                "hold_time": hold_time
            }
        else:
            self.mapping[gesture_name]["hold_time"] = hold_time

        self._save()

    def get_action(self, gesture_name):
        if gesture_name in self.mapping:
            return self.mapping[gesture_name].get("action", "")
        return ""

    def get_hold_time(self, gesture_name):
        if gesture_name in self.mapping:
            return self.mapping[gesture_name].get("hold_time", DEFAULT_HOLD_TIME)
        return DEFAULT_HOLD_TIME

    def remove_gesture(self, gesture_name):
        if gesture_name in self.mapping:
            del self.mapping[gesture_name]
            self._save()

    def get_all_mappings(self):
        return self.mapping

    def sync_with_labels(self, labels):
        updated = False

        # Remove mappings not in dataset
        for gesture in list(self.mapping.keys()):
            if gesture not in labels:
                del self.mapping[gesture]
                updated = True

        # Ensure all labels exist
        for label in labels:
            if label not in self.mapping:
                self.mapping[label] = {
                    "action": "",
                    "hold_time": DEFAULT_HOLD_TIME
                }
                updated = True

        if updated:
            self._save()
