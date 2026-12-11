import socket
from loguru import logger

class DNSChecker:
    @staticmethod
    def query_dns_direct(domain, dns_server="1.1.1.1"):
        """
        Sends a raw UDP DNS request to a public DNS resolver targeting the A record.
        Returns the resolved IP address string, or None if failed.
        """
        # Format domain query: e.g. "google.com" -> 6google3com0
        parts = domain.split(".")
        qname = b""
        for p in parts:
            qname += bytes([len(p)]) + p.encode('utf-8')
        qname += b"\x00"
        
        # DNS header: Transaction ID: 0x1234, Flags: 0x0100 (Standard Query)
        # Questions: 1, Answer RRs: 0, Authority RRs: 0, Additional RRs: 0
        header = bytes.fromhex("123401000001000000000000")
        tail = bytes.fromhex("00010001") # Type A (1), Class IN (1)
        packet = header + qname + tail
        
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.8)
        try:
            sock.sendto(packet, (dns_server, 53))
            data, _ = sock.recvfrom(1024)
            
            # Find the query section in the response, the answers are appended after it
            idx = data.find(qname)
            if idx != -1:
                # Skip qname + Type (2 bytes) + Class (2 bytes)
                ans_start = idx + len(qname) + 4
                
                # Iterate through response records if multiple (simple parsing of first A record)
                if len(data) >= ans_start + 16:
                    # Skip Type (2), Class (2), TTL (4), Data Length (2) -> 10 bytes offset
                    len_idx = ans_start + 10
                    data_len = int.from_bytes(data[len_idx:len_idx+2], byteorder='big')
                    addr_idx = ans_start + 12
                    
                    if data_len == 4 and len(data) >= addr_idx + 4:
                        ip_bytes = data[addr_idx:addr_idx+4]
                        return ".".join(str(b) for b in ip_bytes)
        except Exception as e:
            logger.debug(f"Direct DNS query socket error for {domain} via {dns_server}: {e}")
        finally:
            sock.close()
        return None

    @staticmethod
    def audit_dns_hijack():
        """
        Audits system DNS resolvers against public DNS resolvers for anomalies.
        Returns (is_hijacked, description, details_log)
        """
        # Audit a set of popular, stable domains
        test_domains = ["google.com", "wikipedia.org", "netflix.com"]
        hijack_count = 0
        details = []
        
        for domain in test_domains:
            try:
                # 1. Resolve using local system resolver
                local_ip = socket.gethostbyname(domain)
            except Exception:
                details.append(f"• Local system failed to resolve {domain}.")
                continue
                
            # 2. Resolve using public Cloudflare DNS (direct UDP packet)
            direct_ip = DNSChecker.query_dns_direct(domain, "1.1.1.1")
            
            # 3. Resolve using public Google DNS fallback
            if not direct_ip:
                direct_ip = DNSChecker.query_dns_direct(domain, "8.8.8.8")
                
            if not direct_ip:
                details.append(f"• Public DNS query timed out for {domain}.")
                continue
                
            # Compare IPs
            if local_ip != direct_ip:
                # CDNs often return different IPs depending on geographic locations
                # We do a basic validation check: if they share the first two octets, they belong to the same CDN subnet range (highly likely not hijacked)
                loc_parts = local_ip.split(".")
                dir_parts = direct_ip.split(".")
                
                if loc_parts[0] != dir_parts[0] or loc_parts[1] != dir_parts[1]:
                    # Double-check if the local IP resolves to a private space (sinkhole redirection)
                    is_private = (
                        local_ip.startswith("192.168.") or 
                        local_ip.startswith("10.") or 
                        local_ip.startswith("172.16.") or
                        local_ip == "127.0.0.1"
                    )
                    
                    details.append(
                        f"⚠️ DNS Divergence for {domain}:\n"
                        f"  - Local Resolver returned: {local_ip} " + ("(Private/Redirect)" if is_private else "") + "\n"
                        f"  - Public DNS returned: {direct_ip}"
                    )
                    hijack_count += 1
                else:
                    details.append(f"🟢 {domain} resolved to matching subnet blocks ({local_ip} / {direct_ip}).")
            else:
                details.append(f"🟢 {domain} resolved identically to: {local_ip}")
                
        # If 2 or more domains are completely mismatched, flag it!
        if hijack_count >= 2:
            desc = "DNS Hijacking Detected: Local DNS queries are being redirected to anomalous IP addresses."
            return True, desc, "\n".join(details)
            
        return False, "DNS resolution is secure and matches public authority values.", "\n".join(details)
