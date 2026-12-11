import json
import os
from loguru import logger

SETTINGS_FILE = "config/settings.json"

class AppSettings:
    def __init__(self):
        self.settings = {
            "theme": "dark",
            "subnet": "",
            "monitor_interval": 15,
            "notifications_enabled": True
        }
        self.load()

    def load(self):
        if os.path.exists(SETTINGS_FILE):
            try:
                with open(SETTINGS_FILE, "r") as f:
                    data = json.load(f)
                    self.settings.update(data)
                logger.info("Application settings loaded from JSON config.")
            except Exception as e:
                logger.error(f"Error loading settings file: {e}")
        else:
            # Ensure config dir exists
            os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
            self.save()

    def save(self):
        try:
            with open(SETTINGS_FILE, "w") as f:
                json.dump(self.settings, f, indent=4)
            logger.info("Application settings written to JSON config.")
        except Exception as e:
            logger.error(f"Error saving settings: {e}")

    def get(self, key, default=None):
        return self.settings.get(key, default)

    def set(self, key, value):
        self.settings[key] = value
        self.save()
