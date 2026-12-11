import socket
import ssl
from PySide6.QtCore import QThread, Signal
from loguru import logger
from concurrent.futures import ThreadPoolExecutor, as_completed

# Common ports and their standard services
COMMON_PORTS = {
    21: ("FTP", "TCP"),
    22: ("SSH", "TCP"),
    23: ("Telnet", "TCP"),
    25: ("SMTP", "TCP"),
    53: ("DNS", "TCP/UDP"),
    80: ("HTTP", "TCP"),
    110: ("POP3", "TCP"),
    135: ("RPC", "TCP"),
    139: ("NetBIOS", "TCP"),
    143: ("IMAP", "TCP"),
    443: ("HTTPS", "TCP"),
    445: ("SMB", "TCP"),
    465: ("SMTPS", "TCP"),
    548: ("AFP", "TCP"),
    587: ("SMTP-submission", "TCP"),
    631: ("IPP", "TCP/UDP"),
    993: ("IMAPS", "TCP"),
    995: ("POP3S", "TCP"),
    1433: ("MSSQL", "TCP"),
    1521: ("Oracle", "TCP"),
    1900: ("SSDP", "UDP"),
    3306: ("MySQL", "TCP"),
    3389: ("RDP", "TCP"),
    5432: ("PostgreSQL", "TCP"),
    5900: ("VNC", "TCP"),
    8080: ("HTTP-Proxy", "TCP"),
    8443: ("HTTPS-Alt", "TCP")
}

class PortScannerWorker(QThread):
    # Signals for UI communication
    progress_updated = Signal(int, int)  # current, total
    port_found = Signal(dict)           # Dict containing port details
    scan_completed = Signal(list)       # List of open ports discovered

    def __init__(self, device_id, ip, ports=None, timeout=1.0, max_threads=50):
        super().__init__()
        self.device_id = device_id
        self.ip = ip
        # Use common ports if none specified
        self.ports = ports if ports else list(COMMON_PORTS.keys())
        self.timeout = timeout
        self.max_threads = max_threads
        self.running = True

    def run(self):
        logger.info(f"Starting port scan on {self.ip} for {len(self.ports)} ports...")
        open_ports = []
        total_ports = len(self.ports)
        current = 0

        # We will scan TCP ports in parallel using a thread pool
        with ThreadPoolExecutor(max_workers=self.max_threads) as executor:
            future_to_port = {
                executor.submit(self.scan_tcp_port, port): port for port in self.ports
            }
            
            for future in as_completed(future_to_port):
                if not self.running:
                    break
                
                port = future_to_port[future]
                current += 1
                self.progress_updated.emit(current, total_ports)
                
                try:
                    result = future.result()
                    if result and result["State"] == "Open":
                        open_ports.append(result)
                        self.port_found.emit(result)
                except Exception as e:
                    logger.error(f"Error scanning port {port}: {e}")

        logger.info(f"Port scan on {self.ip} finished. Found {len(open_ports)} open port(s).")
        self.scan_completed.emit(open_ports)

    def scan_tcp_port(self, port):
        """
        Attempts a TCP connection to a port, grubs service banners, and flags security risks.
        Returns a dict if open, else None.
        """
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        try:
            # Connect to port
            result = sock.connect_ex((self.ip, port))
            if result == 0:
                # Port is open, try banner grabbing
                service, _ = COMMON_PORTS.get(port, ("Unknown", "TCP"))
                version = ""
                risk_level = "Low"
                
                # Assign Risk levels for unencrypted or highly vulnerable services
                if port in (21, 23):  # Telnet, FTP
                    risk_level = "Critical"
                    version = self.grab_banner(sock, port)
                elif port in (80, 445, 139):  # HTTP, SMB, NetBIOS
                    risk_level = "Medium"
                    if port == 80:
                        version = self.grab_http_banner(self.ip, port, ssl_secure=False)
                    else:
                        version = "Windows SMB Service"
                elif port == 443:
                    risk_level = "Low"
                    version = self.grab_http_banner(self.ip, port, ssl_secure=True)
                elif port in (22, 3389): # SSH, RDP
                    risk_level = "Low" # Standard secure remote services
                    if port == 22:
                        version = self.grab_banner(sock, port)
                    else:
                        version = "RDP Service"
                else:
                    # Generic banner grab
                    version = self.grab_banner(sock, port)
                
                if not version:
                    version = "N/A"
                    
                return {
                    "DeviceID": self.device_id,
                    "Port": port,
                    "Protocol": "TCP",
                    "Service": service,
                    "State": "Open",
                    "Version": version,
                    "RiskLevel": risk_level
                }
        except Exception as e:
            logger.debug(f"Exception scanning port {port} on {self.ip}: {e}")
        finally:
            sock.close()
        return None

    def grab_banner(self, sock, port):
        """
        Standard socket banner-grabbing.
        Reads whatever the service outputs first (such as SSH or SMTP greeting).
        """
        try:
            # We don't send anything first, just wait for greeting
            # (Works for SSH, FTP, SMTP, Telnet)
            if port in (21, 22, 25, 110, 143):
                banner = sock.recv(1024).decode("utf-8", errors="ignore").strip()
                # Clean up the banner
                return banner.replace("\r", "").replace("\n", " ").strip()
        except Exception:
            pass
        return ""

    def grab_http_banner(self, ip, port, ssl_secure=False):
        """
        Queries HTTP server for headers to extract Server banner and web page HTML Title.
        """
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1.5)
            
            if ssl_secure:
                context = ssl._create_unverified_context()
                sock = context.wrap_socket(sock, server_hostname=ip)
                
            sock.connect((ip, port))
            # Send standard HTTP GET request to parse HTML title as well
            req = "GET / HTTP/1.1\r\nHost: {}\r\nUser-Agent: Mozilla/5.0\r\nConnection: close\r\n\r\n".format(ip)
            sock.sendall(req.encode("utf-8"))
            
            # Read response chunks
            chunks = []
            while True:
                data = sock.recv(2048)
                if not data:
                    break
                chunks.append(data)
            resp = b"".join(chunks).decode("utf-8", errors="ignore")
            
            server_header = "Web Server"
            title = ""
            
            # Look for Server: header
            for line in resp.split("\r\n"):
                if line.lower().startswith("server:"):
                    server_header = line[7:].strip()
                    break
            
            # Look for HTML <title> tag
            lower_resp = resp.lower()
            start_tag = lower_resp.find("<title>")
            if start_tag != -1:
                end_tag = lower_resp.find("</title>", start_tag)
                if end_tag != -1:
                    title = resp[start_tag + 7:end_tag].strip().replace("\n", "").replace("\r", "")
            
            if title:
                return f"{server_header} (Title: {title})"
            return server_header
        except Exception:
            pass
        finally:
            try:
                sock.close()
            except Exception:
                pass
        return "Web Server"

    def stop(self):
        self.running = False
