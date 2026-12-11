import time
import socket
import psutil
from PySide6.QtCore import QThread, Signal
from loguru import logger

# Application signatures
APP_SIGNATURES = {
    # Browsers
    "chrome.exe": ("Web Browsing", "Chrome"),
    "msedge.exe": ("Web Browsing", "Edge"),
    "firefox.exe": ("Web Browsing", "Firefox"),
    "opera.exe": ("Web Browsing", "Opera"),
    "brave.exe": ("Web Browsing", "Brave"),
    # Streaming
    "spotify.exe": ("Streaming", "Spotify"),
    "vlc.exe": ("Streaming", "VLC Media Player"),
    "netflix.exe": ("Streaming", "Netflix Client"),
    # Gaming
    "steam.exe": ("Gaming", "Steam Client"),
    "steamwebhelper.exe": ("Gaming", "Steam Helper"),
    "valorant.exe": ("Gaming", "Valorant"),
    "leagueoflegends.exe": ("Gaming", "League of Legends"),
    "minecraft.exe": ("Gaming", "Minecraft"),
    "javaw.exe": ("Gaming", "Minecraft/Java Game"),
    "fortniteclient-win64-shipping.exe": ("Gaming", "Fortnite"),
    # Messaging
    "whatsapp.exe": ("Messaging", "WhatsApp Desktop"),
    "telegram.exe": ("Messaging", "Telegram Desktop"),
    "discord.exe": ("Messaging", "Discord"),
    "signal.exe": ("Messaging", "Signal"),
    # Conferencing
    "zoom.exe": ("Video Conferencing", "Zoom Client"),
    "teams.exe": ("Video Conferencing", "Microsoft Teams"),
    "googlemeet.exe": ("Video Conferencing", "Google Meet Link"),
    # File Storage / Sync
    "onedrive.exe": ("File Sync", "OneDrive"),
    "dropbox.exe": ("File Sync", "Dropbox"),
    "googledrivefs.exe": ("File Sync", "Google Drive"),
    "nextcloud.exe": ("File Sync", "Nextcloud")
}

# Domain mapping for browser activities
IP_DOMAIN_CACHE = {}

def get_domain_from_ip(ip):
    if not ip or ip.startswith("127.0.") or ip.startswith("192.168.") or ip.startswith("10."):
        return None
        
    if ip in IP_DOMAIN_CACHE:
        return IP_DOMAIN_CACHE[ip]
        
    # Standard non-blocking query fallback
    try:
        host, _, _ = socket.gethostbyaddr(ip)
        # Simplify domain (e.g. video-edge-xyz.twitch.tv -> twitch.tv)
        parts = host.split(".")
        if len(parts) >= 2:
            domain = ".".join(parts[-2:])
            IP_DOMAIN_CACHE[ip] = domain
            return domain
    except Exception:
        pass
        
    IP_DOMAIN_CACHE[ip] = None
    return None

class ActivityMonitorWorker(QThread):
    # Emits dictionary of processed activities
    activity_updated = Signal(dict)

    def __init__(self, interval_ms=1000):
        super().__init__()
        self.interval = interval_ms / 1000.0
        self.running = True
        self.last_io_stats = {} # pid -> (read_bytes, write_bytes, timestamp)

    def run(self):
        logger.info("Local network activity monitoring thread started.")
        
        while self.running:
            try:
                process_groups = {} # pid -> list of connections
                
                try:
                    connections = psutil.net_connections(kind='inet')
                    for c in connections:
                        if c.pid and c.status == 'ESTABLISHED':
                            if c.pid not in process_groups:
                                process_groups[c.pid] = []
                            process_groups[c.pid].append(c)
                except (psutil.AccessDenied, Exception) as net_err:
                    logger.debug(f"psutil.net_connections failed: {net_err}. Using process iteration fallback.")
                    # Fallback for non-admin on Windows: query process-level connections
                    for p in psutil.process_iter(['pid', 'name']):
                        try:
                            # Skip system/service processes we can't access anyway
                            p_conns = p.connections(kind='inet')
                            if p_conns:
                                for c in p_conns:
                                    if c.status == 'ESTABLISHED':
                                        if p.pid not in process_groups:
                                            process_groups[p.pid] = []
                                        process_groups[p.pid].append(c)
                        except (psutil.AccessDenied, psutil.NoSuchProcess):
                            continue

                current_time = time.time()
                activities = {}
                
                # Check active processes
                for pid, conns in process_groups.items():
                    try:
                        p = psutil.Process(pid)
                        name = p.name().lower()
                        
                        # Calculate read/write rates as throughput indicators
                        dl_rate = 0.0
                        ul_rate = 0.0
                        try:
                            io = p.io_counters()
                            current_io = (io.read_bytes, io.write_bytes)
                            
                            if pid in self.last_io_stats:
                                last_read, last_write, last_t = self.last_io_stats[pid]
                                dt = current_time - last_t
                                if dt > 0:
                                    dl_rate = max(0.0, (io.read_bytes - last_read) / dt) # Bytes/sec
                                    ul_rate = max(0.0, (io.write_bytes - last_write) / dt)
                                    
                            self.last_io_stats[pid] = (io.read_bytes, io.write_bytes, current_time)
                        except (psutil.AccessDenied, Exception):
                            pass
                        
                        # Identify category
                        category = "General Network"
                        app_name = p.name()
                        
                        if name in APP_SIGNATURES:
                            category, app_name = APP_SIGNATURES[name]
                        
                        # Build protocol list
                        protocols = set()
                        destinations = []
                        
                        for c in conns:
                            proto = "TCP" if c.type == socket.SOCK_STREAM else "UDP"
                            protocols.add(proto)
                            
                            # Deduce domains for browsers
                            if category == "Web Browsing" and c.raddr:
                                r_ip = c.raddr.ip
                                domain = get_domain_from_ip(r_ip)
                                if domain:
                                    destinations.append(domain)
                                    
                                    # Dynamically override category if streaming domains are matched
                                    if "youtube" in domain or "googlevideo" in domain:
                                        category = "Streaming"
                                        app_name = "YouTube"
                                    elif "netflix" in domain:
                                        category = "Streaming"
                                        app_name = "Netflix"
                                    elif "spotify" in domain:
                                        category = "Streaming"
                                        app_name = "Spotify"
                                    elif "github" in domain:
                                        category = "Developer"
                                        app_name = "GitHub"
                                    elif "openai" in domain or "chatgpt" in domain:
                                        category = "AI / OpenAI"
                                        app_name = "ChatGPT"

                        # Aggregate details
                        dl_kb = dl_rate / 1024.0
                        ul_kb = ul_rate / 1024.0
                        
                        # Filter out silent processes with 0 traffic to keep dashboard clean
                        if dl_kb > 0.05 or ul_kb > 0.05 or category != "General Network":
                            # Standardize destinations representation
                            dest_str = "None"
                            if destinations:
                                dest_str = ", ".join(list(set(destinations))[:3])
                                
                            activities[pid] = {
                                "PID": pid,
                                "Process": app_name,
                                "Category": category,
                                "DownloadRate": dl_kb, # KB/s
                                "UploadRate": ul_kb, # KB/s
                                "Connections": len(conns),
                                "Protocols": ", ".join(list(protocols)),
                                "Destination": dest_str
                            }
                            
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                        
                # 3. Compile stats & send to UI
                self.activity_updated.emit(activities)
                
            except Exception as e:
                logger.error(f"Error in ActivityMonitorWorker loop: {e}")
                
            time.sleep(self.interval)

    def stop(self):
        self.running = False
