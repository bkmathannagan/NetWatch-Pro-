class CVEAuditor:
    @staticmethod
    def audit_device_services(ports_list):
        """
        Audits scanned port banner version strings and flags matching CVE vulnerability definitions.
        ports_list should be a list of dicts containing: Port, Service, Version, Protocol.
        Returns a list of alert dicts containing: Port, Protocol, CVE, Risk, Description.
        """
        vulnerabilities = []
        
        for p in ports_list:
            port = p.get("Port")
            service = (p.get("Service") or "").lower()
            version = (p.get("Version") or "")
            version_lower = version.lower()
            protocol = p.get("Protocol", "TCP")
            
            # Rule 1: Protocol-level plain text exposures
            if port == 21 or service == "ftp":
                vulnerabilities.append({
                    "Port": port,
                    "Protocol": protocol,
                    "CVE": "PLAINTEXT-CREDENTIALS-FTP",
                    "Risk": "High",
                    "Description": "Insecure Protocol: FTP transmits usernames and passwords in cleartext. Upgrade to SFTP or FTPS."
                })
            elif port == 23 or service == "telnet":
                vulnerabilities.append({
                    "Port": port,
                    "Protocol": protocol,
                    "CVE": "PLAINTEXT-CREDENTIALS-TELNET",
                    "Risk": "Critical",
                    "Description": "Insecure Protocol: Telnet exposes command sessions and administrative passwords. Disable immediately and use SSH."
                })
            elif port == 80 or service == "http":
                # Web console without encryption
                vulnerabilities.append({
                    "Port": port,
                    "Protocol": protocol,
                    "CVE": "UNENCRYPTED-HTTP-CONSOLE",
                    "Risk": "Medium",
                    "Description": "Insecure Console: HTTP administration panel exposes session cookies to local network interception. Enable HTTPS."
                })
            elif port == 1900 or service == "ssdp" or service == "upnp":
                vulnerabilities.append({
                    "Port": port,
                    "Protocol": protocol,
                    "CVE": "UPNP-AMPLIFICATION-RISK",
                    "Risk": "Medium",
                    "Description": "Service Exposure: UPnP/SSDP services are susceptible to reflection DDoS amplification and buffer overflows."
                })
                
            # Rule 2: Specific version banner heuristics
            if not version:
                continue
                
            # Apache Httpd checks
            if "apache" in version_lower and ("httpd" in version_lower or "/" in version_lower):
                # Look for versions prior to 2.4.50
                # E.g. "Apache/2.4.41"
                import re
                ver_match = re.search(r"2\.4\.(\d+)", version)
                if ver_match:
                    sub_ver = int(ver_match.group(1))
                    if sub_ver < 50:
                        vulnerabilities.append({
                            "Port": port,
                            "Protocol": protocol,
                            "CVE": "CVE-2021-41773",
                            "Risk": "High",
                            "Description": f"Apache Web Server version {version} is vulnerable to remote path traversal and code execution."
                        })
                        
            # OpenSSH vulnerabilities
            elif "openssh" in version_lower:
                # Look for version numbers using regex
                import re
                ver_match = re.search(r"openssh_(\d+)\.(\d+)", version_lower)
                if ver_match:
                    major = int(ver_match.group(1))
                    minor = int(ver_match.group(2))
                    
                    # regreSSHion CVE-2024-6387 check (8.5p1 to 9.7p1)
                    if (major == 8 and minor >= 5) or (major == 9 and minor < 8):
                        vulnerabilities.append({
                            "Port": port,
                            "Protocol": protocol,
                            "CVE": "CVE-2024-6387",
                            "Risk": "Critical",
                            "Description": f"OpenSSH version {version} contains the 'regreSSHion' vulnerability, allowing unauthenticated remote code execution as root."
                        })
                    # Double free memory CVE-2021-28041 check (versions prior to 8.5)
                    elif major < 8 or (major == 8 and minor < 5):
                        vulnerabilities.append({
                            "Port": port,
                            "Protocol": protocol,
                            "CVE": "CVE-2021-28041",
                            "Risk": "High",
                            "Description": f"OpenSSH version {version} is vulnerable to double-free memory corruption during authentication."
                        })
                        
            # Dropbear checks
            elif "dropbear" in version_lower:
                import re
                # Dropbear format: Dropbear v2015.68
                ver_match = re.search(r"201(\d)", version_lower)
                if ver_match:
                    year_sub = int(ver_match.group(1))
                    if year_sub < 6: # earlier than 2016
                        vulnerabilities.append({
                            "Port": port,
                            "Protocol": protocol,
                            "CVE": "CVE-2016-7479",
                            "Risk": "High",
                            "Description": f"Dropbear SSH version {version} is vulnerable to format string memory corruption and execution."
                        })
                        
            # IIS checks
            elif "microsoft-iis" in version_lower or "iis/" in version_lower:
                if any(x in version_lower for x in ["6.0", "7.5", "8.0"]):
                    vulnerabilities.append({
                        "Port": port,
                        "Protocol": protocol,
                        "CVE": "OBSOLETE-IIS-SERVER",
                        "Risk": "High",
                        "Description": f"Obsolete web server: IIS version {version} is deprecated and lacks security patches."
                    })
                    
        return vulnerabilities
