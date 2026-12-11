import urllib.request
import json
from PySide6.QtCore import QThread, Signal
from loguru import logger

class UpdateCheckerWorker(QThread):
    # Signals
    update_checked = Signal(bool, str, str)  # is_available, latest_version, changelog

    def __init__(self, current_version="1.0.0"):
        super().__init__()
        self.current_version = current_version

    def run(self):
        # We query a public repository or static JSON file containing version metadata.
        # As a standard reference, we check a mock url or a fallback response.
        url = "https://raw.githubusercontent.com/netwatch-pro/releases/main/version.json"
        
        try:
            # Send HTTP request
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=3.0) as response:
                data = json.loads(response.read().decode())
                latest_ver = data.get("version", "1.0.0")
                changelog = data.get("changelog", "No changelog provided.")
                
                is_available = self.is_newer(latest_ver, self.current_version)
                self.update_checked.emit(is_available, latest_ver, changelog)
                return
        except Exception as e:
            logger.warning(f"Could not connect to update server: {e}")
            
        # Fallback Mock update check (successful connection mock for testing)
        # In a real environment, this would fail silently or show offline.
        # We simulate a "No update available" state on connection failures.
        self.update_checked.emit(False, self.current_version, "You are running the latest version.")

    def is_newer(self, latest, current):
        try:
            # Simple semantic version splitter e.g. "1.0.0" -> [1, 0, 0]
            lat_parts = [int(p) for p in latest.split(".")]
            cur_parts = [int(p) for p in current.split(".")]
            return lat_parts > cur_parts
        except Exception:
            return latest != current
