from loguru import logger
from datetime import datetime

class AnomalyDetector:
    def __init__(self, db_manager):
        self.db = db_manager

    def run_checks(self):
        """
        Executes all anomaly scanning rules against the active SQLite database.
        Returns a list of alerts generated.
        """
        devices = self.db.get_devices()
        if not devices:
            return []
            
        anomalies = []
        
        # 1. Rule: Duplicate IPs (ARP Spoofing / IP Conflicts)
        ip_groups = {}
        for d in devices:
            ip = d["IP"]
            mac = d["MAC"]
            status = d["Status"]
            if ip and mac and status == "Online":
                if ip not in ip_groups:
                    ip_groups[ip] = []
                ip_groups[ip].append(d)
                
        for ip, dev_list in ip_groups.items():
            if len(dev_list) > 1:
                macs = [d["MAC"] for d in dev_list]
                # Check if MACs are actually different
                if len(set(macs)) > 1:
                    mac_str = ", ".join(macs)
                    desc = f"IP Conflict / ARP Spoofing: Multiple MAC addresses ({mac_str}) are associated with the same IP address ({ip})."
                    # We report the anomaly for the first device
                    anomalies.append({
                        "DeviceID": dev_list[0]["DeviceID"],
                        "Type": "Security Warning",
                        "Description": desc
                    })
                    
        # 2. Rule: MAC Vendor Mismatch (Potential Spoofing / Impersonation)
        for d in devices:
            hostname = (d["Hostname"] or "").lower()
            vendor = (d["Vendor"] or "").lower()
            device_id = d["DeviceID"]
            
            if not hostname or not vendor or vendor == "unknown":
                continue
                
            # Hostname claims Apple, but MAC vendor is not Apple
            if any(x in hostname for x in ["iphone", "ipad", "macbook", "imac", "apple"]) and "apple" not in vendor:
                desc = f"MAC Vendor Mismatch: Device hostname suggests Apple product ({d['Hostname']}), but MAC vendor prefix resolves to {d['Vendor']}."
                anomalies.append({
                    "DeviceID": device_id,
                    "Type": "Security Warning",
                    "Description": desc
                })
            
            # Hostname claims Printer, but MAC vendor is mobile/generic chip
            elif "printer" in hostname and any(x in vendor for x in ["samsung", "huawei", "xiaomi", "oneplus"]):
                desc = f"MAC Vendor Mismatch: Hostname suggests printer ({d['Hostname']}), but hardware vendor prefix is a mobile phone chipset ({d['Vendor']})."
                anomalies.append({
                    "DeviceID": device_id,
                    "Type": "Security Warning",
                    "Description": desc
                })

        # 3. Rule: Connection Flapping (Ping Flapping)
        for d in devices:
            device_id = d["DeviceID"]
            hostname = d["Hostname"] or d["IP"]
            
            try:
                # Get last 20 ping points
                history = self.db.get_ping_history(device_id, limit=20)
                if len(history) >= 6:
                    toggles = 0
                    last_status = None
                    
                    for h in history:
                        # latency >= 0 is online, < 0 is offline (-1.0)
                        current_status = "Online" if h["Latency"] >= 0 else "Offline"
                        if last_status is not None and last_status != current_status:
                            toggles += 1
                        last_status = current_status
                        
                    if toggles >= 4: # toggled state 4 or more times in last 20 polls
                        desc = f"Network Instability / Flapping: Device {hostname} toggled online/offline {toggles} times recently, indicating potential wireless interference or MAC conflict."
                        anomalies.append({
                            "DeviceID": device_id,
                            "Type": "Security Warning",
                            "Description": desc
                        })
            except Exception as e:
                logger.error(f"Error checking ping flapping for {device_id}: {e}")

        # 4. Rule: Rogue Devices (Un-whitelisted active devices)
        for d in devices:
            if d.get("Status") == "Online" and not d.get("IsWhitelisted"):
                device_id = d["DeviceID"]
                hostname = d["Hostname"] or d["IP"]
                desc = f"Rogue Device Alert: Unapproved device {hostname} ({d['IP']}) MAC: {d['MAC'] or 'N/A'} is active on the subnet."
                anomalies.append({
                    "DeviceID": device_id,
                    "Type": "Rogue Device Detected",
                    "Description": desc
                })

        # 5. Save new anomalies to alerts database, preventing duplicate logs
        saved_alerts = []
        try:
            # Get existing active unresolved alerts
            active_alerts = self.db.get_alerts(limit=200, show_resolved=False)
            # Create a set of (DeviceID, Description) to easily check duplication
            existing_set = {(a["DeviceID"], a["Description"]) for a in active_alerts}
            
            for anomaly in anomalies:
                dev_id = anomaly["DeviceID"]
                desc = anomaly["Description"]
                atype = anomaly["Type"]
                
                if (dev_id, desc) not in existing_set:
                    # Log alert
                    self.db.log_alert(dev_id, atype, desc)
                    saved_alerts.append(anomaly)
                    logger.warning(f"[ANOMALY DETECTED] Device: {dev_id} - {desc}")
                else:
                    # Already logged, ignore to avoid spamming
                    pass
        except Exception as e:
            logger.error(f"Error saving scanned anomalies: {e}")
            
        return saved_alerts
