from loguru import logger

class SecurityAnalyzer:
    def __init__(self, db_manager):
        self.db = db_manager

    def analyze_device_security(self, device_id):
        """
        Analyzes the open ports of a device, generates vulnerability alerts,
        and computes a security score out of 100.
        Returns a dict: { "score": int, "grade": str, "vulnerabilities": [dict], "recommendations": [str] }
        """
        device = self.db.get_device(device_id)
        if not device:
            return {
                "score": 100,
                "grade": "A+",
                "vulnerabilities": [],
                "recommendations": ["Device not found in inventory."]
            }

        ports = self.db.get_ports(device_id)
        
        score = 100
        vulnerabilities = []
        recommendations = []
        
        open_ports_set = {p["Port"] for p in ports if p["State"] == "Open"}

        # 1. Check for Telnet (Port 23)
        if 23 in open_ports_set:
            score -= 35
            vulnerabilities.append({
                "port": 23,
                "service": "Telnet",
                "risk": "Critical",
                "description": "Telnet service is running. This protocol transmits all data (including usernames and passwords) in plain text."
            })
            recommendations.append("Disable the Telnet service immediately and use SSH (Port 22) for remote command-line access.")

        # 2. Check for FTP (Port 21)
        if 21 in open_ports_set:
            score -= 25
            vulnerabilities.append({
                "port": 21,
                "service": "FTP",
                "risk": "Critical",
                "description": "FTP service is running. FTP transmits credentials and files unencrypted, making it vulnerable to packet sniffing."
            })
            recommendations.append("Replace FTP with SFTP (SSH File Transfer Protocol) or FTPS (FTP over SSL/TLS).")

        # 3. Check for SMB (Port 445 / 139)
        if 445 in open_ports_set or 139 in open_ports_set:
            score -= 15
            vulnerabilities.append({
                "port": 445 if 445 in open_ports_set else 139,
                "service": "SMB",
                "risk": "Medium",
                "description": "SMB file-sharing port is exposed. Unprotected SMB shares can expose sensitive files and make the device vulnerable to lateral network attacks."
            })
            recommendations.append("Ensure SMBv1 is disabled. Configure firewall rules to restrict SMB traffic to authorized IPs, and enforce strong password policies.")

        # 4. Check for RDP (Port 3389)
        if 3389 in open_ports_set:
            score -= 15
            vulnerabilities.append({
                "port": 3389,
                "service": "RDP",
                "risk": "Medium",
                "description": "RDP Remote Desktop is open. RDP is a high-value target for hackers using brute-force credentials or exploiting protocol bugs."
            })
            recommendations.append("Restrict RDP access using a VPN or network firewall. Ensure Network Level Authentication (NLA) is enabled.")

        # 5. Check for HTTP (Port 80)
        if 80 in open_ports_set:
            score -= 5
            vulnerabilities.append({
                "port": 80,
                "service": "HTTP",
                "risk": "Low",
                "description": "Unencrypted HTTP server interface is accessible. Communication is readable by third parties on the local network."
            })
            recommendations.append("Configure the HTTP server to redirect traffic to HTTPS (Port 443) and install an SSL certificate.")

        # 6. Check for UPnP (Port 1900 / SSDP)
        # We check if UPnP metadata was found or if port 1900 was scanned as open
        if 1900 in open_ports_set:
            score -= 10
            vulnerabilities.append({
                "port": 1900,
                "service": "UPnP",
                "risk": "Medium",
                "description": "UPnP service is open. UPnP can allow malicious software on the device to automatically open incoming ports on your router."
            })
            recommendations.append("Disable UPnP on the device and on the local router if it is not explicitly required.")

        # Clamp score between 0 and 100
        score = max(0, min(100, score))
        
        # Calculate grade
        if score >= 95:
            grade = "A+"
        elif score >= 90:
            grade = "A"
        elif score >= 80:
            grade = "B"
        elif score >= 70:
            grade = "C"
        elif score >= 60:
            grade = "D"
        else:
            grade = "F"

        # General recommendations if device is totally clean
        if not vulnerabilities:
            recommendations.append("Device configuration appears secure. Continue periodic scans to audit changes.")

        return {
            "score": score,
            "grade": grade,
            "vulnerabilities": vulnerabilities,
            "recommendations": recommendations
        }
