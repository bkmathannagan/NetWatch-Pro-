import time
from PySide6.QtCore import QThread, Signal
from loguru import logger
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys
import subprocess
import re

class PingMonitor(QThread):
    # Signals to communicate with the main UI thread
    device_status_updated = Signal(str, str, float)  # DeviceID, Status, Latency
    device_offline_alert = Signal(str, str)         # DeviceID, Hostname
    device_online_alert = Signal(str, str)          # DeviceID, Hostname

    def __init__(self, db_manager, alert_manager=None, interval_seconds=15):
        super().__init__()
        self.db = db_manager
        self.alert_manager = alert_manager
        self.interval = interval_seconds
        self.running = True

    def run(self):
        logger.info(f"PingMonitor background worker started (interval: {self.interval}s).")
        
        while self.running:
            try:
                devices = self.db.get_devices()
                if not devices:
                    time.sleep(2)
                    continue
                
                # Filter out devices that don't have valid IPs
                active_devices = [d for d in devices if d.get("IP")]
                
                logger.debug(f"PingMonitor: Pinging {len(active_devices)} devices...")
                
                # Ping in parallel
                with ThreadPoolExecutor(max_workers=30) as executor:
                    futures = {
                        executor.submit(self.ping_device, d): d for d in active_devices
                    }
                    
                    for future in as_completed(futures):
                        device = futures[future]
                        device_id = device["DeviceID"]
                        old_status = device.get("Status", "Offline")
                        hostname = device.get("Hostname", "Unknown")
                        
                        try:
                            ip, is_alive, latency = future.result()
                            new_status = "Online" if is_alive else "Offline"
                            
                            # Log ping latency to history
                            self.db.log_ping(device_id, latency if is_alive else -1.0, 0.0 if is_alive else 100.0)
                            
                            # Update DB if status or latency changed
                            if old_status != new_status:
                                # Save status update in DB
                                self.db.save_device({
                                    "DeviceID": device_id,
                                    "IP": ip,
                                    "MAC": device.get("MAC"),
                                    "Status": new_status
                                })
                                
                                # Dispatch alerts & signals
                                if new_status == "Offline" and old_status == "Online":
                                    desc = f"Device {hostname} ({ip}) went offline."
                                    logger.warning(desc)
                                    self.db.log_presence(device_id, "Left")
                                    self.device_offline_alert.emit(device_id, hostname)
                                    if self.alert_manager:
                                        self.alert_manager.trigger_alert(device_id, "Device Offline", desc)
                                        
                                elif new_status == "Online" and old_status == "Offline":
                                    desc = f"Device {hostname} ({ip}) came back online."
                                    logger.info(desc)
                                    self.db.log_presence(device_id, "Arrived")
                                    self.device_online_alert.emit(device_id, hostname)
                                    if self.alert_manager:
                                        self.alert_manager.trigger_alert(device_id, "Device Online", desc)
                                        
                            self.device_status_updated.emit(device_id, new_status, latency)
                            
                        except Exception as e:
                            logger.error(f"PingMonitor error pinging device {device_id}: {e}")
                            
            except Exception as ex:
                logger.error(f"PingMonitor main loop error: {ex}")
                
            # Sleep in small increments to allow rapid thread stopping
            for _ in range(self.interval):
                if not self.running:
                    break
                time.sleep(1)
                
        logger.info("PingMonitor background worker stopped.")

    def ping_device(self, device):
        """
        Runs a quick ping command for a device.
        Returns (ip, is_alive, latency_ms)
        """
        ip = device["IP"]
        if sys.platform.startswith("win"):
            cmd = ["ping", "-n", "1", "-w", "700", ip]
        else:
            cmd = ["ping", "-c", "1", "-W", "1", ip]
            
        try:
            startupinfo = None
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0
                
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, startupinfo=startupinfo)
            stdout, _ = p.communicate()
            
            if p.returncode == 0:
                rt_match = re.search(r"(?:time|tiempo)[=<]\s*(\d+(?:\.\d+)?)ms", stdout.decode("utf-8", errors="ignore"), re.IGNORECASE)
                rt_time = float(rt_match.group(1)) if rt_match else 1.0
                return ip, True, rt_time
        except Exception:
            pass
            
        return ip, False, -1.0

    def stop(self):
        self.running = False
        self.wait()
