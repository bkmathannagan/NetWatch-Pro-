import re
from loguru import logger

# Curated MAC address prefix (OUI) mapping for major manufacturers.
# MAC prefixes are standard 3 octets (first 6 hex characters).
OUI_DATABASE = {
    # Apple
    "00:03:93": "Apple", "00:05:02": "Apple", "00:0A:27": "Apple", "00:0A:95": "Apple",
    "00:10:FA": "Apple", "00:1C:B3": "Apple", "00:1E:C2": "Apple", "00:1F:5B": "Apple",
    "00:21:E9": "Apple", "00:22:41": "Apple", "00:23:12": "Apple", "00:23:32": "Apple",
    "00:24:36": "Apple", "00:25:00": "Apple", "00:25:4B": "Apple", "00:26:08": "Apple",
    "00:26:B0": "Apple", "00:26:BB": "Apple", "00:30:65": "Apple", "00:88:30": "Apple",
    "04:0C:CE": "Apple", "04:1E:64": "Apple", "04:26:65": "Apple", "04:48:9A": "Apple",
    "04:52:F3": "Apple", "04:54:53": "Apple", "04:D3:CF": "Apple", "04:DB:56": "Apple",
    "0C:15:39": "Apple", "0C:3E:9F": "Apple", "0C:4D:E9": "Apple", "0C:51:01": "Apple",
    "0C:74:C2": "Apple", "0C:BC:9F": "Apple", "0C:D7:46": "Apple", "10:1C:0C": "Apple",
    "10:40:F3": "Apple", "10:93:E9": "Apple", "10:9A:DD": "Apple", "14:10:9F": "Apple",
    "14:20:5F": "Apple", "14:5A:05": "Apple", "14:8F:C6": "Apple", "14:99:E2": "Apple",
    "18:20:32": "Apple", "18:AF:61": "Apple", "18:E8:29": "Apple", "20:3C:AE": "Apple",
    "20:7C:8F": "Apple", "20:9B:CD": "Apple", "20:A2:E4": "Apple", "20:C9:D0": "Apple",
    "24:24:0E": "Apple", "24:58:70": "Apple", "24:A0:74": "Apple", "24:AB:81": "Apple",
    "24:E3:14": "Apple", "24:F0:94": "Apple", "28:0B:5C": "Apple", "28:37:37": "Apple",
    "28:5A:EB": "Apple", "28:6A:BA": "Apple", "28:CF:E9": "Apple", "2C:20:0B": "Apple",
    "2C:30:33": "Apple", "2C:33:61": "Apple", "2C:F0:A2": "Apple", "30:07:4D": "Apple",
    "30:35:AD": "Apple", "30:57:97": "Apple", "30:8C:FB": "Apple", "30:A5:A1": "Apple",
    "30:D9:D9": "Apple", "34:08:BC": "Apple", "34:12:98": "Apple", "34:15:9E": "Apple",
    "34:36:3B": "Apple", "34:4B:50": "Apple", "34:51:C9": "Apple", "34:A3:95": "Apple",
    "34:AB:37": "Apple", "34:AF:2C": "Apple", "34:C0:59": "Apple", "34:E2:FD": "Apple",
    "38:0F:4A": "Apple", "38:48:F8": "Apple", "38:66:F0": "Apple", "38:71:DE": "Apple",
    "38:89:2C": "Apple", "38:CA:DA": "Apple", "3C:07:54": "Apple", "3C:15:C2": "Apple",
    "3C:D0:F8": "Apple", "3C:E0:72": "Apple", "40:30:04": "Apple", "40:3C:FC": "Apple",
    "40:4D:7F": "Apple", "40:9C:28": "Apple", "40:A6:D9": "Apple", "40:B3:95": "Apple",
    "40:D3:2D": "Apple", "44:00:10": "Apple", "44:2A:60": "Apple", "44:4C:0C": "Apple",
    "44:81:C0": "Apple", "44:D8:84": "Apple", "44:FB:5A": "Apple", "48:3B:38": "Apple",
    "48:43:7C": "Apple", "48:4B:AA": "Apple", "48:74:6E": "Apple", "48:D7:05": "Apple",
    "48:E9:F1": "Apple", "4C:1E:43": "Apple", "4C:32:75": "Apple", "4C:56:9D": "Apple",
    "4C:7C:5F": "Apple", "4C:B1:CD": "Apple", "50:06:04": "Apple", "50:32:37": "Apple",
    "50:7A:C5": "Apple", "50:BC:96": "Apple", "50:E5:49": "Apple", "54:26:96": "Apple",
    "54:33:CB": "Apple", "54:4E:90": "Apple", "54:72:4F": "Apple", "54:99:63": "Apple",
    "54:AE:27": "Apple", "54:E4:3A": "Apple", "54:EC:2F": "Apple", "58:1F:28": "Apple",
    "58:40:3E": "Apple", "58:55:CA": "Apple", "58:B0:35": "Apple", "58:E6:BA": "Apple",
    "5C:59:48": "Apple", "5C:8D:4E": "Apple", "5C:95:AE": "Apple", "5C:96:9D": "Apple",
    "5C:97:F3": "Apple", "5C:AD:CF": "Apple", "5C:F5:DA": "Apple", "5C:F9:38": "Apple",
    
    # Samsung
    "00:02:78": "Samsung", "00:07:AB": "Samsung", "00:09:A7": "Samsung", "00:12:47": "Samsung",
    "00:12:FB": "Samsung", "00:15:99": "Samsung", "00:16:6C": "Samsung", "00:17:C9": "Samsung",
    "00:18:AF": "Samsung", "00:1B:98": "Samsung", "00:1C:C6": "Samsung", "00:1D:F6": "Samsung",
    "00:1E:7D": "Samsung", "00:1F:CC": "Samsung", "00:21:D2": "Samsung", "00:23:3D": "Samsung",
    "00:24:90": "Samsung", "00:25:14": "Samsung", "00:26:37": "Samsung", "04:18:0F": "Samsung",
    "04:B0:E7": "Samsung", "08:08:C2": "Samsung", "08:37:3D": "Samsung", "08:EC:A9": "Samsung",
    
    # Intel (often generic PCs / Laptops)
    "00:03:47": "Intel", "00:04:23": "Intel", "00:08:A1": "Intel", "00:13:02": "Intel",
    "00:13:E8": "Intel", "00:15:00": "Intel", "00:16:EA": "Intel", "00:18:DE": "Intel",
    "00:1B:77": "Intel", "00:1C:C0": "Intel", "00:1D:E0": "Intel", "00:1F:3C": "Intel",
    "00:21:5C": "Intel", "00:21:6A": "Intel", "00:22:FA": "Intel", "00:23:14": "Intel",
    "00:24:D7": "Intel", "00:27:0E": "Intel", "00:27:10": "Intel", "00:DB:DF": "Intel",
    "04:EA:56": "Intel", "08:11:96": "Intel", "08:9E:01": "Intel", "10:3B:59": "Intel",
    
    # Hewlett Packard / HP
    "00:04:09": "HP", "00:08:02": "HP", "00:0B:CD": "HP", "00:0E:7F": "HP",
    "00:0F:20": "HP", "00:10:83": "HP", "00:11:0A": "HP", "00:11:85": "HP",
    "00:12:79": "HP", "00:13:21": "HP", "00:14:38": "HP", "00:15:60": "HP",
    "00:16:35": "HP", "00:17:08": "HP", "00:18:FE": "HP", "00:19:BB": "HP",
    "00:1A:4B": "HP", "00:1B:78": "HP", "00:1C:C4": "HP", "00:1E:0B": "HP",
    "00:1F:29": "HP", "00:20:EA": "HP", "00:21:5A": "HP", "00:22:64": "HP",
    "00:23:47": "HP", "00:24:81": "HP", "00:25:61": "HP", "00:25:B3": "HP",
    "00:26:55": "HP", "00:30:C1": "HP", "00:50:C2": "HP", "00:90:B1": "HP",
    
    # Dell
    "00:06:5B": "Dell", "00:08:74": "Dell", "00:0B:DB": "Dell", "00:0D:56": "Dell",
    "00:0F:1F": "Dell", "00:11:43": "Dell", "00:12:3F": "Dell", "00:13:72": "Dell",
    "00:14:22": "Dell", "00:15:C5": "Dell", "00:16:F7": "Dell", "00:18:8B": "Dell",
    "00:19:B9": "Dell", "00:1A:A0": "Dell", "00:1C:23": "Dell", "00:1D:09": "Dell",
    "00:1E:4F": "Dell", "00:1F:29": "Dell", "00:21:70": "Dell", "00:21:9B": "Dell",
    "00:22:19": "Dell", "00:23:AE": "Dell", "00:24:E8": "Dell", "00:25:64": "Dell",
    "00:26:B9": "Dell", "14:18:77": "Dell", "18:03:73": "Dell", "18:66:DA": "Dell",
    
    # Cisco
    "00:01:42": "Cisco", "00:01:43": "Cisco", "00:01:64": "Cisco", "00:01:97": "Cisco",
    "00:02:16": "Cisco", "00:02:4A": "Cisco", "00:02:B9": "Cisco", "00:02:FC": "Cisco",
    "00:03:E3": "Cisco", "00:04:27": "Cisco", "00:04:4D": "Cisco", "00:04:9A": "Cisco",
    "00:05:31": "Cisco", "00:05:5E": "Cisco", "00:06:28": "Cisco", "00:06:52": "Cisco",
    
    # Raspberry Pi
    "00:0F:60": "Raspberry Pi", "18:D6:C7": "Raspberry Pi", "28:CD:C1": "Raspberry Pi",
    "3A:35:41": "Raspberry Pi", "B8:27:EB": "Raspberry Pi", "D8:3A:DD": "Raspberry Pi",
    "E4:5F:01": "Raspberry Pi",
    
    # TP-LINK
    "00:19:E3": "TP-LINK", "00:21:27": "TP-LINK", "00:23:CD": "TP-LINK", "00:25:86": "TP-LINK",
    "10:7B:EF": "TP-LINK", "14:CF:92": "TP-LINK", "18:A6:F7": "TP-LINK", "18:D6:C7": "TP-LINK",
    "20:F4:C3": "TP-LINK", "30:B5:C2": "TP-LINK", "3C:46:D8": "TP-LINK", "3C:83:71": "TP-LINK",
    "40:16:9F": "TP-LINK", "40:25:C2": "TP-LINK", "50:C7:BF": "TP-LINK", "54:E6:FC": "TP-LINK",
    
    # Netgear
    "00:09:5B": "Netgear", "00:0F:B5": "Netgear", "00:14:6C": "Netgear", "00:18:4D": "Netgear",
    "00:1B:2F": "Netgear", "00:1F:33": "Netgear", "00:22:3F": "Netgear", "00:24:B2": "Netgear",
    "00:26:F2": "Netgear", "04:A1:51": "Netgear", "08:BD:43": "Netgear", "10:0D:7F": "Netgear",
    
    # Synology
    "00:11:32": "Synology", "00:22:3A": "Synology", "90:09:D0": "Synology", "D8:49:2F": "Synology",
    
    # QNAP
    "00:08:9B": "QNAP", "00:18:0A": "QNAP", "24:5E:BE": "QNAP",
    
    # Sony
    "00:01:4A": "Sony", "00:04:1F": "Sony", "00:0A:D9": "Sony", "00:13:A9": "Sony",
    "00:15:C1": "Sony", "00:19:C5": "Sony", "00:1D:0D": "Sony", "00:1E:45": "Sony",
    "00:24:33": "Sony", "00:24:BE": "Sony", "04:5D:4B": "Sony", "08:00:46": "Sony",
    
    # Google
    "00:1A:11": "Google", "3C:5A:B4": "Google", "B4:75:0E": "Google", "DA:A1:19": "Google",
    "F4:F5:D8": "Google",
    
    # Microsoft
    "00:03:FF": "Microsoft", "00:12:5A": "Microsoft", "00:1D:D8": "Microsoft",
    "00:22:48": "Microsoft", "00:25:AE": "Microsoft", "00:50:F2": "Microsoft",
    
    # LG
    "00:05:C9": "LG Electronics", "00:0E:7B": "LG Electronics", "00:16:B4": "LG Electronics",
    "00:1C:62": "LG Electronics", "00:1E:B3": "LG Electronics", "00:22:A6": "LG Electronics",
    "00:26:E2": "LG Electronics", "3C:BD:3E": "LG Electronics",
    
    # Asus
    "00:0E:8E": "Asus", "00:11:D8": "Asus", "00:15:F2": "Asus", "00:18:F3": "Asus",
    "00:1A:92": "Asus", "00:1B:FC": "Asus", "00:1D:60": "Asus", "00:1E:8C": "Asus",
    "00:1F:C6": "Asus", "00:22:15": "Asus", "00:23:54": "Asus", "00:24:8C": "Asus",
    "00:26:18": "Asus", "04:92:26": "Asus", "08:60:6E": "Asus", "10:BF:48": "Asus",
    
    # Lenovo
    "00:12:FE": "Lenovo", "00:50:94": "Lenovo", "08:3E:8E": "Lenovo", "14:36:C6": "Lenovo",
    
    # Huawei
    "00:0F:E2": "Huawei", "00:18:82": "Huawei", "00:1E:10": "Huawei", "00:22:A1": "Huawei",
    "04:25:C5": "Huawei", "08:19:A6": "Huawei", "0C:37:DC": "Huawei",
    
    # Xiaomi
    "00:9E:C8": "Xiaomi", "18:59:36": "Xiaomi", "28:6C:07": "Xiaomi", "34:80:B3": "Xiaomi",
    "38:A4:ED": "Xiaomi", "50:3A:A0": "Xiaomi", "64:09:80": "Xiaomi", "8C:BE:BE": "Xiaomi",
    
    # Ubiquiti
    "00:15:6D": "Ubiquiti", "00:27:22": "Ubiquiti", "04:18:D6": "Ubiquiti", "24:A4:3C": "Ubiquiti",
    "70:A5:6A": "Ubiquiti", "78:8A:20": "Ubiquiti", "80:2A:A8": "Ubiquiti", "F0:9F:C2": "Ubiquiti",

    # Epson (Printers)
    "00:00:48": "Seiko Epson", "00:26:AB": "Seiko Epson", "54:52:00": "Seiko Epson",
    "9C:AE:D3": "Seiko Epson", "AC:18:26": "Seiko Epson"
}

def lookup_vendor(mac):
    """
    Looks up vendor using standard MAC OUI (first 3 octets).
    mac should be formatted as '00:11:22:33:44:55' or similar.
    """
    if not mac:
        return "Unknown"
        
    cleaned_mac = mac.replace("-", ":").upper()
    prefix = ":".join(cleaned_mac.split(":")[:3])
    
    return OUI_DATABASE.get(prefix, "Unknown")

def fingerprint_device(device):
    """
    Categorizes the device and attempts OS detection.
    Evaluates:
    - Hostname
    - MAC Vendor
    - SSDP headers, SNMP info
    - Open ports (if present in device dict)
    
    Returns a dict with 'Type' and 'OS'.
    """
    hostname = (device.get("Hostname") or "").lower()
    mac = device.get("MAC") or ""
    vendor = lookup_vendor(mac)
    if vendor == "Unknown" and device.get("Vendor"):
        vendor = device.get("Vendor")
        
    metadata = device.get("Metadata") or {}
    upnp_info = metadata.get("UPnP_Info") or {}
    snmp_info = metadata.get("SNMP_Info") or ""
    
    ports = [p["Port"] for p in device.get("ports_list", [])]

    # Initialize defaults
    device_type = "Desktop"
    os_name = "Windows"
    
    # Low-level checks
    upnp_str = str(upnp_info).lower()
    snmp_str = snmp_info.lower()
    vendor_lower = vendor.lower()

    # Determine OS
    if "windows" in hostname or "win-" in hostname or "microsoft" in vendor_lower:
        os_name = "Windows"
    elif "apple" in vendor_lower or "macbook" in hostname or "imac" in hostname:
        if "iphone" in hostname or "ipad" in hostname or "watch" in hostname:
            os_name = "iOS"
        else:
            os_name = "macOS"
    elif "android" in hostname or "galaxy" in hostname or "samsung" in vendor_lower or "google" in vendor_lower or "xiaomi" in vendor_lower or "huawei" in vendor_lower:
        os_name = "Android"
    elif "linux" in snmp_str or "ubuntu" in hostname or "debian" in hostname or "centos" in hostname or "synology" in vendor_lower or "qnap" in vendor_lower or "raspberry" in vendor_lower:
        os_name = "Linux"
    elif "router" in hostname or "gateway" in hostname or "cisco" in vendor_lower or "netgear" in vendor_lower or "tp-link" in vendor_lower or "ubiquiti" in vendor_lower:
        os_name = "Embedded OS"
    elif 3389 in ports:
        os_name = "Windows"
    elif 22 in ports:
        # Very common on Linux/Ssh systems
        os_name = "Linux"
        
    # Determine Category Type
    if "printer" in hostname or "laserjet" in hostname or "officejet" in hostname or "epson" in vendor_lower or "canon" in vendor_lower or 9100 in ports or 631 in ports:
        device_type = "Printer"
        os_name = "Embedded OS"
    elif "tv" in hostname or "roku" in hostname or "chromecast" in hostname or "bravia" in hostname or "samsung tv" in upnp_str or "lg netcast" in upnp_str or "smarttv" in upnp_str:
        device_type = "Smart TV"
        os_name = "Android" if "android" in upnp_str else "Embedded OS"
    elif "nas" in hostname or "synology" in vendor_lower or "qnap" in vendor_lower or "readynas" in hostname or 548 in ports:
        device_type = "NAS"
        os_name = "Linux"
    elif "iphone" in hostname or "ipad" in hostname or os_name == "iOS":
        device_type = "iPhone"
        os_name = "iOS"
    elif "android" in hostname or "phone" in hostname or "mobile" in hostname or (os_name == "Android" and ("samsung" in vendor_lower or "google" in vendor_lower or "xiaomi" in vendor_lower or "oneplus" in vendor_lower)):
        device_type = "Android"
        os_name = "Android"
    elif "camera" in hostname or "ipcam" in hostname or "hikvision" in hostname or "dahua" in hostname or "amcrest" in hostname or 554 in ports:
        device_type = "Camera"
        os_name = "Embedded OS"
    elif "switch" in hostname or "catalyst" in hostname or "d-link" in vendor_lower and "switch" in hostname:
        device_type = "Switch"
        os_name = "Embedded OS"
    elif "ap-" in hostname or "accesspoint" in hostname or "ubiquiti" in vendor_lower or "unifi" in hostname or "mikrotik" in vendor_lower:
        device_type = "Access Point"
        os_name = "Embedded OS"
    elif "router" in hostname or "gateway" in hostname or "modem" in hostname or "netgear" in vendor_lower or "tp-link" in vendor_lower or "linksys" in vendor_lower or "cisco" in vendor_lower or ip_is_gateway(device.get("IP")):
        device_type = "Router"
        os_name = "Embedded OS"
    elif "xbox" in hostname or "playstation" in hostname or "nintendo" in hostname or "wii" in hostname or "gaming" in hostname:
        device_type = "Gaming Console"
        os_name = "Embedded OS"
    elif "raspberry" in vendor_lower or "pi" in hostname:
        device_type = "IoT"
        os_name = "Linux"
    elif "server" in hostname or "linux" in snmp_str or ("linux" in hostname and 80 in ports):
        device_type = "Linux Server"
        os_name = "Linux"
    elif "winserver" in hostname or "windowsserver" in hostname:
        device_type = "Windows Server"
        os_name = "Windows"
    else:
        # Default choices based on OS
        if os_name == "Windows":
            device_type = "Desktop"
        elif os_name == "macOS":
            device_type = "Laptop" if "book" in hostname else "Desktop"
        elif os_name == "Linux":
            device_type = "Linux Server"
        elif os_name == "Android":
            device_type = "Android"
        else:
            device_type = "IoT"

    logger.debug(f"Fingerprinted {device.get('IP')} ({hostname}): Type={device_type}, OS={os_name}, Vendor={vendor}")
    return {
        "Vendor": vendor,
        "Type": device_type,
        "OS": os_name
    }

def ip_is_gateway(ip):
    """
    Simple check if IP is a common gateway address (.1 or .254)
    """
    if not ip:
        return False
    parts = ip.split(".")
    if len(parts) == 4:
        return parts[3] in ("1", "254")
    return False
