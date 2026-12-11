import time
from PySide6.QtCore import QThread, Signal
from loguru import logger
from modules.discovery.fingerprint import fingerprint_device

class NetworkScannerScheduler(QThread):
    # Signals
    scan_started = Signal()
    scan_completed = Signal(list)
    new_device_found = Signal(str, str) # IP, Hostname

    def __init__(self, db_manager, scanner, alert_manager, interval_seconds=300):
        super().__init__()
        self.db = db_manager
        self.scanner = scanner
        self.alert_mgr = alert_manager
        self.interval = interval_seconds
        self.running = True

    def run(self):
        logger.info(f"NetworkScannerScheduler started (interval: {self.interval}s).")
        # Wait a few seconds after startup before the first background scan
        time.sleep(5)
        
        while self.running:
            try:
                logger.info("Scheduler: Starting scheduled background network discovery scan...")
                self.scan_started.emit()
                
                # Get current device IDs to check for new ones
                existing_devices = {d["DeviceID"] for d in self.db.get_devices()}
                
                # Run the scan sweep
                results = self.scanner.scan_network()
                
                scanned_ids = set()
                new_devices_list = []
                
                for r in results:
                    fingerprint = fingerprint_device(r)
                    r["Vendor"] = fingerprint["Vendor"]
                    r["Type"] = fingerprint["Type"]
                    r["OS"] = fingerprint["OS"]
                    
                    dev_id = self.db.save_device(r)
                    if dev_id:
                        scanned_ids.add(dev_id)
                        # Check if it's a new device
                        if dev_id not in existing_devices:
                            new_devices_list.append(r)
                            
                # Mark other devices offline
                all_devices = self.db.get_devices()
                for d in all_devices:
                    d_id = d["DeviceID"]
                    if d_id not in scanned_ids and d.get("Status") == "Online":
                        d["Status"] = "Offline"
                        self.db.save_device(d)
                        self.db.log_alert(d_id, "Device Offline", f"Device {d.get('Hostname')} ({d.get('IP')}) went offline during background scan.")
                
                # Run anomaly checks on the fresh scan results
                from modules.security.anomaly_detector import AnomalyDetector
                detector = AnomalyDetector(self.db)
                detector.run_checks()
                
                # Run DNS hijacking check
                try:
                    from modules.security.dns_checker import DNSChecker
                    is_hijacked, dns_desc, _ = DNSChecker.audit_dns_hijack()
                    if is_hijacked:
                        self.db.log_alert("DNS_GATEWAY", "DNS Hijack Threat", dns_desc)
                        if self.alert_mgr:
                            self.alert_mgr.trigger_alert("DNS_GATEWAY", "DNS Hijack Threat", dns_desc)
                except Exception as dns_err:
                    logger.error(f"DNS Hijack auditor error in scheduler: {dns_err}")

                # Run Router security audit
                try:
                    from modules.security.router_auditor import RouterAuditor
                    gateway_ip = self.scanner.get_gateway_ip()
                    if gateway_ip and gateway_ip != "0.0.0.0":
                        audit_res = RouterAuditor.audit_gateway(gateway_ip)
                        for w in audit_res["Warnings"]:
                            if "❌" in w or "CRITICAL" in w:
                                self.db.log_alert("ROUTER_GATEWAY", "Router Vulnerability", w)
                                if self.alert_mgr:
                                    self.alert_mgr.trigger_alert("ROUTER_GATEWAY", "Router Vulnerability", w)
                except Exception as router_err:
                    logger.error(f"Router auditor error in scheduler: {router_err}")

                # Run background speed/latency quality benchmark
                try:
                    import socket
                    import time
                    ping_list = []
                    for _ in range(4):
                        t0 = time.time()
                        try:
                            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                            s.settimeout(0.5)
                            s.connect(("8.8.8.8", 80))
                            s.close()
                            ping_list.append((time.time() - t0) * 1000.0)
                        except Exception:
                            pass
                        time.sleep(0.1)
                    if ping_list:
                       ping_avg = sum(ping_list) / len(ping_list)
                       diffs = [abs(ping_list[j] - ping_list[j-1]) for j in range(1, len(ping_list))]
                       jitter = sum(diffs) / len(diffs) if diffs else 0.0
                       self.db.log_speed_test(0.0, 0.0, ping_avg, jitter)
                except Exception as speed_err:
                    logger.error(f"Background speed test monitor error in scheduler: {speed_err}")
                
                # Trigger alerts for new devices
                for nd in new_devices_list:
                    ip = nd.get("IP")
                    host = nd.get("Hostname") or "Unknown"
                    desc = f"New device discovered on subnet: {host} ({ip}) MAC: {nd.get('MAC') or 'N/A'}"
                    logger.warning(desc)
                    self.new_device_found.emit(ip, host)
                    if self.alert_mgr:
                        self.alert_mgr.trigger_alert(nd["DeviceID"], "New Device", desc)
                        
                self.scan_completed.emit(results)
                
            except Exception as e:
                logger.error(f"Error in NetworkScannerScheduler loop: {e}")
                
            # Sleep in 1-second increments to allow quick thread cancellation
            for _ in range(self.interval):
                if not self.running:
                    break
                time.sleep(1)
                
        logger.info("NetworkScannerScheduler stopped.")

    def stop(self):
        self.running = False
        self.wait()
