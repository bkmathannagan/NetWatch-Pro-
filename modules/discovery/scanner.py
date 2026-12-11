import socket
import subprocess
import re
import os
import sys
import struct
from concurrent.futures import ThreadPoolExecutor, as_completed
from loguru import logger
import psutil

def get_local_ip_and_subnet():
    """
    Finds the active local IP address and subnet mask.
    Returns (ip, subnet_mask, subnet_prefix_network) or (None, None, None).
    """
    # 1. Get active interface IP by creating a dummy UDP connection
    temp_ip = None
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 1))
        temp_ip = s.getsockname()[0]
    except Exception as e:
        logger.warning(f"Could not determine local IP through connection: {e}")
        # Fallback to hostname lookup
        try:
            temp_ip = socket.gethostbyname(socket.gethostname())
        except Exception:
            pass
    finally:
        s.close()
        
    if not temp_ip or temp_ip == "127.0.0.1":
        logger.error("Active local IP not detected. Not connected to a network.")
        return None, None, None

    # 2. Find netmask corresponding to this local IP using psutil
    netmask = "255.255.255.0" # default fallback
    for interface, addrs in psutil.net_if_addrs().items():
        for addr in addrs:
            if addr.family == socket.AF_INET and addr.address == temp_ip:
                if addr.netmask:
                    netmask = addr.netmask
                    break
    
    # Calculate network prefix
    try:
        ip_octets = [int(o) for o in temp_ip.split(".")]
        mask_octets = [int(o) for o in netmask.split(".")]
        net_octets = [str(ip_octets[i] & mask_octets[i]) for i in range(4)]
        subnet_network = ".".join(net_octets)
        return temp_ip, netmask, subnet_network
    except Exception as e:
        logger.error(f"Error calculating subnet network: {e}")
        # Default fallback
        parts = temp_ip.split(".")
        return temp_ip, "255.255.255.0", f"{parts[0]}.{parts[1]}.{parts[2]}.0"

class NetworkScanner:
    def __init__(self, subnet=None):
        self.local_ip, self.netmask, self.subnet = get_local_ip_and_subnet()
        if subnet:
            self.subnet = subnet
        logger.info(f"Scanner initialized. Local IP: {self.local_ip}, Subnet: {self.subnet}, Netmask: {self.netmask}")

    def ping_ip(self, ip):
        """
        Pings a single IP. On Windows, -n 1 sends 1 packet, -w 800 sets timeout to 800ms.
        Returns (ip, is_alive, response_time_ms)
        """
        if sys.platform.startswith("win"):
            cmd = ["ping", "-n", "1", "-w", "800", ip]
        else:
            cmd = ["ping", "-c", "1", "-W", "1", ip]
            
        try:
            # Run ping subprocess. We hide the console window on Windows.
            startupinfo = None
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0
            
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, startupinfo=startupinfo)
            stdout, _ = p.communicate()
            
            if p.returncode == 0:
                # Try to extract round-trip time from ping output
                rt_match = re.search(r"(?:time|tiempo)[=<]\s*(\d+(?:\.\d+)?)ms", stdout.decode("utf-8", errors="ignore"), re.IGNORECASE)
                rt_time = float(rt_match.group(1)) if rt_match else 1.0
                return ip, True, rt_time
        except Exception as e:
            logger.debug(f"Ping exception for {ip}: {e}")
            
        return ip, False, -1.0

    def run_ping_sweep(self):
        """
        Sweeps the local /24 subnet using a thread pool.
        Populates the system's local ARP cache.
        """
        if not self.subnet:
            logger.error("No subnet available to sweep.")
            return []
            
        # Generate all 254 host IPs for a /24 subnet
        base_ip = ".".join(self.subnet.split(".")[:3])
        ips = [f"{base_ip}.{i}" for i in range(1, 255)]
        
        logger.info(f"Starting ping sweep on subnet {base_ip}.0/24...")
        alive_hosts = []
        
        with ThreadPoolExecutor(max_workers=80) as executor:
            future_to_ip = {executor.submit(self.ping_ip, ip): ip for ip in ips}
            for future in as_completed(future_to_ip):
                ip, is_alive, rt_time = future.result()
                if is_alive:
                    alive_hosts.append({"IP": ip, "Latency": rt_time})
                    
        logger.info(f"Ping sweep completed. Found {len(alive_hosts)} responsive hosts.")
        return alive_hosts

    def parse_arp_table(self):
        """
        Runs 'arp -a' and parses the output to associate IPs with MAC addresses.
        Returns a dict mapping IP -> MAC.
        """
        arp_dict = {}
        try:
            startupinfo = None
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0
                
            stdout = subprocess.check_output(["arp", "-a"], startupinfo=startupinfo).decode("utf-8", errors="ignore")
            
            # Pattern to match IP and MAC address in arp -a output
            # Supports both Windows and standard styles
            pattern = re.compile(
                r"^\s*([0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})\s+"
                r"([0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2}[:-][0-9a-fA-F]{2})\s+",
                re.MULTILINE
            )
            
            for match in pattern.finditer(stdout):
                ip = match.group(1)
                # Standardize MAC format to UPPERCASE with colons
                mac = match.group(2).replace("-", ":").upper()
                
                # Exclude broadcast and multicast addresses
                if not ip.endswith(".255") and not ip.startswith("224.") and mac != "FF:FF:FF:FF:FF:FF":
                    arp_dict[ip] = mac
                    
        except Exception as e:
            logger.error(f"Error reading/parsing ARP table: {e}")
            
        return arp_dict

    def query_netbios(self, ip, timeout=0.8):
        """
        Sends a NetBIOS node status request to port 137.
        Returns hostname and workgroup if responsive, otherwise None.
        """
        # NetBIOS Wildcard Query Packet (node status request)
        packet = b"\x80\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00\x20\x43\x4b\x41\x41" + \
                 b"\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41" + \
                 b"\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x41\x00\x00\x21\x00\x01"
        
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        try:
            sock.sendto(packet, (ip, 137))
            data, _ = sock.recvfrom(1024)
            # Parse NetBIOS Name response (RFC 1002)
            if len(data) > 56:
                num_names = data[56]
                offset = 57
                names = []
                for _ in range(num_names):
                    if offset + 18 > len(data):
                        break
                    name_bytes = data[offset:offset+15].strip()
                    name_type = data[offset+15]
                    # Filter out non-printable chars
                    name = "".join(chr(b) for b in name_bytes if 32 <= b < 127).strip()
                    # Type 0x00 is Workstation Service (host name), Type 0x20 is File Server
                    if name:
                        names.append((name, name_type))
                    offset += 18
                
                # Extract first workstation name
                host_names = [n[0] for n in names if n[1] == 0x00]
                if host_names:
                    return host_names[0]
                elif names:
                    return names[0][0]
        except Exception:
            pass
        finally:
            sock.close()
        return None

    def query_ssdp(self, ip, timeout=0.8):
        """
        Queries UPnP SSDP on UDP port 1900 to get description URL.
        Returns the headers/location if responsive, otherwise None.
        """
        ssdp_req = (
            "M-SEARCH * HTTP/1.1\r\n"
            "HOST: 239.255.255.250:1900\r\n"
            "MAN: \"ssdp:discover\"\r\n"
            "MX: 1\r\n"
            "ST: ssdp:all\r\n\r\n"
        )
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        try:
            # We send to the unicast IP port 1900
            sock.sendto(ssdp_req.encode("utf-8"), (ip, 1900))
            data, _ = sock.recvfrom(2048)
            resp = data.decode("utf-8", errors="ignore")
            
            # Look for location or server headers
            location = re.search(r"LOCATION:\s*(.+)", resp, re.IGNORECASE)
            server = re.search(r"SERVER:\s*(.+)", resp, re.IGNORECASE)
            
            info = {}
            if location:
                info["Location"] = location.group(1).strip()
            if server:
                info["Server"] = server.group(1).strip()
            return info if info else None
        except Exception:
            pass
        finally:
            sock.close()
        return None

    def query_snmp_sysdescr(self, ip, timeout=0.8):
        """
        Sends a raw SNMP v1 GET request for sysDescr (1.3.6.1.2.1.1.1.0) using public community.
        Returns system description string if responsive.
        """
        # Raw ASN.1 encoded SNMP v1 GetRequest packet for 1.3.6.1.2.1.1.1.0 (sysDescr)
        # Community string: "public"
        snmp_get_descr = (
            b"\x30\x29"  # Sequence (length 41)
            b"\x02\x01\x00"  # Version: v1 (0)
            b"\x04\x06\x70\x75\x62\x6c\x69\x63"  # Community: "public"
            b"\xa0\x1c"  # GetRequest-PDU (length 28)
            b"\x02\x04\x1a\x2b\x3c\x4d"  # Request ID
            b"\x02\x01\x00"  # Error status: noError (0)
            b"\x02\x01\x00"  # Error index: 0
            b"\x30\x0e"  # VarBindList (length 14)
            b"\x30\x0c"  # VarBind (length 12)
            b"\x06\x08\x2b\x06\x01\x02\x01\x01\x01\x00"  # OID: 1.3.6.1.2.1.1.1.0
            b"\x05\x00"  # Value: NULL
        )
        
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        try:
            sock.sendto(snmp_get_descr, (ip, 161))
            data, _ = sock.recvfrom(2048)
            # Parse ASN.1 string value at the end of the packet
            # Typically, it's the last element. We search for the Octet String type (0x04)
            # which appears after the OID.
            if len(data) > 30:
                # Locate the OID 1.3.6.1.2.1.1.1.0 in the response
                oid_bytes = b"\x2b\x06\x01\x02\x01\x01\x01\x00"
                oid_idx = data.find(oid_bytes)
                if oid_idx != -1:
                    val_idx = oid_idx + len(oid_bytes)
                    if val_idx < len(data) and data[val_idx] == 0x04:  # Octet String
                        str_len = data[val_idx + 1]
                        # Handle long lengths (ASN.1 encoding)
                        str_start = val_idx + 2
                        if str_len & 0x80:
                            num_bytes = str_len & 0x7F
                            str_len = int.from_bytes(data[str_start:str_start+num_bytes], "big")
                            str_start += num_bytes
                        
                        desc = data[str_start:str_start+str_len].decode("utf-8", errors="ignore")
                        return desc.strip()
        except Exception:
            pass
        finally:
            sock.close()
        return None

    def resolve_hostname(self, ip):
        """
        Reverse DNS hostname query.
        """
        try:
            name, _, _ = socket.gethostbyaddr(ip)
            return name
        except Exception:
            return None

    def query_device_meta(self, ip):
        """
        Queries NetBIOS, SSDP, SNMP, and DNS on a thread pool to retrieve names and signatures.
        """
        meta = {"Hostname": None, "UPnP_Info": None, "SNMP_Info": None, "NetBIOS_Name": None}
        
        with ThreadPoolExecutor(max_workers=4) as executor:
            futures = {
                executor.submit(self.resolve_hostname, ip): "DNS",
                executor.submit(self.query_netbios, ip): "NetBIOS",
                executor.submit(self.query_ssdp, ip): "SSDP",
                executor.submit(self.query_snmp_sysdescr, ip): "SNMP"
            }
            
            for future in as_completed(futures):
                qtype = futures[future]
                try:
                    res = future.result()
                    if res:
                        if qtype == "DNS":
                            meta["Hostname"] = res
                        elif qtype == "NetBIOS":
                            meta["NetBIOS_Name"] = res
                            # Fallback hostname to NetBIOS if DNS failed
                            if not meta["Hostname"]:
                                meta["Hostname"] = res
                        elif qtype == "SSDP":
                            meta["UPnP_Info"] = res
                        elif qtype == "SNMP":
                            meta["SNMP_Info"] = res
                except Exception as e:
                    logger.debug(f"Metadata query {qtype} failed for {ip}: {e}")
                    
        return meta

    def scan_network(self):
        """
        Full network discovery scan pipeline.
        1. Ping sweep subnet to populate ARP tables.
        2. Read local ARP table to get all device IPs and MACs.
        3. Add local interface IP & MAC.
        4. Query device names, SNMP, and UPnP services.
        Returns a list of device dicts.
        """
        # 1. Sweep subnet
        self.run_ping_sweep()
        
        # 2. Get ARP table mappings
        arp_cache = self.parse_arp_table()
        
        # 3. Compile devices list
        devices = []
        
        # Include our local machine first
        local_mac = ""
        for interface, addrs in psutil.net_if_addrs().items():
            # Check if this interface has our local IP
            has_ip = False
            mac_addr = None
            for addr in addrs:
                if addr.family == socket.AF_INET and addr.address == self.local_ip:
                    has_ip = True
                if addr.family == psutil.AF_LINK: # MAC address
                    mac_addr = addr.address.replace("-", ":").upper()
            if has_ip and mac_addr:
                local_mac = mac_addr
                break
                
        # If we have a local IP, ensure it's in the scanned list
        if self.local_ip and self.local_ip not in arp_cache:
            arp_cache[self.local_ip] = local_mac or "LOCAL_INTERFACE"

        # Query metadata for all discovered IPs
        logger.info(f"Retrieving network signatures for {len(arp_cache)} discovered IP(s)...")
        
        # Limit worker thread count to avoid system exhaustion
        with ThreadPoolExecutor(max_workers=20) as executor:
            future_to_device = {}
            for ip, mac in arp_cache.items():
                future_to_device[executor.submit(self.query_device_meta, ip)] = (ip, mac)
                
            for future in as_completed(future_to_device):
                ip, mac = future_to_device[future]
                metadata = future.result()
                
                # Retrieve latency from ping sweep if possible
                latency = 1.0 # fallback
                
                # Check hostname selection priority: DNS -> NetBIOS -> SNMP
                hostname = metadata["Hostname"] or metadata["NetBIOS_Name"] or ""
                if not hostname and metadata["SNMP_Info"]:
                    # Try to extract a clean name from SNMP
                    hostname = metadata["SNMP_Info"].split(",")[0].strip()
                
                # Fallback hostname
                if not hostname:
                    hostname = f"Device-{ip.split('.')[-1]}"
                    
                # Store device metrics
                devices.append({
                    "DeviceID": mac if mac and mac != "LOCAL_INTERFACE" else f"IP-{ip}",
                    "IP": ip,
                    "MAC": mac if mac != "LOCAL_INTERFACE" else local_mac,
                    "Hostname": hostname,
                    "Status": "Online",
                    "Metadata": metadata,
                    "Latency": latency
                })
                
        logger.info(f"Scan complete. Discovered {len(devices)} device(s).")
        return devices
