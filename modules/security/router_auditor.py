import socket
import urllib.request
import base64
from loguru import logger

class RouterAuditor:
    @staticmethod
    def test_tcp_port(ip, port, timeout=0.5):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            res = sock.connect_ex((ip, port))
            return res == 0
        except Exception:
            return False
        finally:
            sock.close()

    @staticmethod
    def check_http_default_creds(ip, port, ssl=False):
        """
        Tests if the gateway router administrative portal exposes default credentials.
        Tests: admin/admin and admin/password.
        """
        scheme = "https" if ssl else "http"
        url = f"{scheme}://{ip}:{port}/"
        
        # Base64 authentication payloads
        creds = {
            "admin:admin": "Basic YWRtaW46YWRtaW4=",
            "admin:password": "Basic YWRtaW46cGFzc3dvcmQ="
        }
        
        for name, header_val in creds.items():
            try:
                # 1. Send request with authorization header
                req = urllib.request.Request(url)
                req.add_header('Authorization', header_val)
                req.add_header('User-Agent', 'Mozilla/5.0')
                
                # Check response code
                with urllib.request.urlopen(req, timeout=1.0) as response:
                    # If we get a successful page return, credentials matched!
                    if response.status == 200:
                        return True, name
            except urllib.error.HTTPError as e:
                # 401 Unauthorized means password didn't match, continue testing
                if e.code == 401:
                    continue
                # Other errors might indicate a valid login page or firewall, continue
            except Exception:
                pass
                
        return False, None

    @staticmethod
    def audit_gateway(gateway_ip):
        """
        Runs port sweeps and credentials tests on the default gateway.
        Returns a dict with audit metrics and warnings list.
        """
        logger.info(f"Auditing gateway security for: {gateway_ip}...")
        
        results = {
            "GatewayIP": gateway_ip,
            "OpenPorts": [],
            "UPnPExposed": False,
            "DefaultLoginExposed": False,
            "DefaultLoginUsed": "",
            "Warnings": [],
            "RiskScore": 0  # 0 to 100 scale
        }
        
        if not gateway_ip or gateway_ip == "0.0.0.0":
            results["Warnings"].append("Default gateway IP is invalid or cannot be resolved.")
            return results
            
        # 1. Test standard admin ports
        admin_ports = [80, 443, 8080, 8443]
        for p in admin_ports:
            if RouterAuditor.test_tcp_port(gateway_ip, p):
                results["OpenPorts"].append(p)
                
        # 2. Test UPnP/SSDP port 1900
        if RouterAuditor.test_tcp_port(gateway_ip, 1900):
            results["UPnPExposed"] = True
            results["Warnings"].append("⚠️ UPnP service port 1900 is open. UPnP can allow local devices to punch firewall holes automatically.")
            results["RiskScore"] += 20
            
        # 3. Test administrative credentials
        for p in results["OpenPorts"]:
            is_ssl = (p in (443, 8443))
            exposed, cred_pair = RouterAuditor.check_http_default_creds(gateway_ip, p, ssl=is_ssl)
            
            if exposed:
                results["DefaultLoginExposed"] = True
                results["DefaultLoginUsed"] = cred_pair
                results["Warnings"].append(f"❌ CRITICAL: Administrative console on port {p} uses default credentials ({cred_pair}).")
                results["RiskScore"] += 60
                break
                
        if results["OpenPorts"]:
            port_str = ", ".join(str(x) for x in results["OpenPorts"])
            results["Warnings"].append(f"ℹ️ Administrative portals exposed on TCP port(s): {port_str}.")
            results["RiskScore"] += 10
            
        # Clamp Risk Score
        results["RiskScore"] = min(100, results["RiskScore"])
        
        logger.info(f"Gateway audit completed. Risk Score: {results['RiskScore']}/100")
        return results
