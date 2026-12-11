import socket
import struct
import re
from PySide6.QtCore import QThread, Signal
from loguru import logger
from modules.discovery.fingerprint import fingerprint_device

class PassiveSniffer(QThread):
    device_discovered = Signal(dict)

    def __init__(self, db_manager):
        super().__init__()
        self.db = db_manager
        self.running = True

    def run(self):
        logger.info("Initializing Passive SSDP Network Sniffer...")
        
        # Multicast SSDP details
        multicast_group = "239.255.255.250"
        port = 1900
        
        # Create socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        
        # Set socket options to share the port with local Windows service
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            # Bind to empty string on port 1900
            sock.bind(('', port))
            
            # Join the multicast group
            mreq = struct.pack("4sl", socket.inet_aton(multicast_group), socket.INADDR_ANY)
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            logger.info("Passive sniffer bound and joined SSDP group successfully.")
        except Exception as e:
            logger.error(f"Failed to initialize raw sniffer socket (port 1900 likely locked): {e}")
            logger.warning("SSDP passive detection deactivated. System falling back to active discovery only.")
            return

        sock.settimeout(2.0)
        
        # Regex to pull IP from URL e.g. http://192.168.1.50:80/xml
        ip_regex = re.compile(r"https?://([\d\.]+)(?::\d+)?/")
        
        while self.running:
            try:
                data, addr = sock.recvfrom(4096)
                ip = addr[0]
                message = data.decode('utf-8', errors='ignore')
                
                # Check for UPnP headers
                location = ""
                server = ""
                
                for line in message.split("\r\n"):
                    if line.upper().startswith("LOCATION:"):
                        location = line[9:].strip()
                    elif line.upper().startswith("SERVER:"):
                        server = line[7:].strip()
                        
                # Extract IP from location URL if possible
                if location:
                    match = ip_regex.match(location)
                    if match:
                        ip = match.group(1)
                        
                # Exclude loopbacks or multicast ranges
                if ip.startswith("127.") or ip.startswith("239.") or ip.startswith("0."):
                    continue
                    
                # Basic fingerprints matching from SSDP server banner
                dev_type = "IoT"
                os_name = "Embedded OS"
                vendor = "Unknown"
                hostname = f"Device-{ip.split('.')[-1]}"
                
                if "Sonos" in server:
                    vendor = "Sonos"
                    dev_type = "Smart TV"
                elif "Windows" in server or "UPnP/1.0" in server:
                    os_name = "Windows"
                    dev_type = "Desktop"
                elif "Linux" in server:
                    os_name = "Linux"
                    
                device_data = {
                    "IP": ip,
                    "MAC": "", # MAC must be paired via ARP table lookup
                    "Vendor": vendor,
                    "Hostname": hostname,
                    "OS": os_name,
                    "Type": dev_type,
                    "Status": "Online",
                    "Notes": f"Passively discovered via SSDP: {server[:100]}"
                }
                
                # Retrieve MAC using system ARP table lookup
                mac = self.resolve_mac(ip)
                if mac:
                    device_data["MAC"] = mac
                    device_data["DeviceID"] = mac
                else:
                    # Fallback to IP as unique ID
                    device_data["DeviceID"] = ip
                    
                # Run fingerprint heuristics
                fp = fingerprint_device(device_data)
                device_data["Vendor"] = fp["Vendor"] if fp["Vendor"] != "Unknown" else device_data["Vendor"]
                device_data["Type"] = fp["Type"]
                device_data["OS"] = fp["OS"]
                
                # Save to database
                self.db.save_device(device_data)
                self.device_discovered.emit(device_data)
                
            except socket.timeout:
                continue
            except Exception as e:
                logger.error(f"Error in passive sniffer loop: {e}")
                
        sock.close()

    def stop(self):
        self.running = False

    def resolve_mac(self, ip):
        """
        Looks up local ARP table cache for MAC of given IP.
        """
        try:
            import subprocess
            out = subprocess.check_output(["arp", "-a", ip], stderr=subprocess.DEVNULL).decode('ascii', errors='ignore')
            for line in out.split("\n"):
                if ip in line:
                    parts = [p.strip() for p in line.split() if p.strip()]
                    if len(parts) >= 2:
                        mac = parts[1].replace("-", ":").upper()
                        # Verify valid mac regex
                        if re.match(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", mac):
                            return mac
        except Exception:
            pass
        return None
