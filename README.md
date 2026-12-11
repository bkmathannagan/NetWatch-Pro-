# 🛡️ NetWatch Pro

**NetWatch Pro** is a professional desktop network discovery, real-time monitoring, activity detection, and security administration suite built for Windows 10/11 using **Python 3.12+** and **PySide6 (Qt6)**.

Designed to work out of the box without requiring Npcap or administrator privileges, NetWatch Pro combines multi-layered LAN discovery, interactive topology mapping, vulnerability auditing, presence tracking, and real-time application traffic monitoring inside a modern Dark/Light themed interface.

---

## ✨ Key Features

### 🔍 Network Discovery & Fingerprinting
- **Multi-Layered LAN Scanner**: Auto-detects active interfaces and subnets, executes a multi-threaded ICMP ping sweep, and parses the local ARP cache alongside NetBIOS, UPnP/SSDP, DNS, and raw SNMP queries.
- **Device Fingerprinting**: Automatically classifies devices into 15+ categories (Router, Server, NAS, Printer, Smart TV, Mobile, etc.) using an offline MAC OUI vendor database and heuristic rules.
- **Subnet Grouping**: Organize and scan across multiple custom subnet profiles.

### 🗺️ Interactive Network Topology Map
- Auto-arranged star topology centered on your gateway router.
- Drag-and-drop device nodes with persistent coordinates saved in SQLite.
- Upload custom **floor-plan blueprint images** as the map background.
- Single-click any node to inspect live diagnostics, and export the diagram as a high-resolution PNG.

### 🕵️‍♂️ Real-Time Activity & Application Monitor
- Tracks active local processes, socket counts, protocols, and real-time upload/download speeds.
- Automatically classifies network activity into categories: **Web Browsing**, **Streaming** (YouTube, Netflix, Spotify), **Gaming** (Steam, Valorant, Minecraft), **Messaging** (WhatsApp, Discord, Telegram), **Video Conferencing** (Zoom, Teams), and **File Sync** (OneDrive, Dropbox, Google Drive).

### 🔐 Security & Vulnerability Auditing
- **Port Scanner & History Differ**: Multi-threaded TCP port scanner with HTTP `<title>` banner grabbing, risk scoring, and automatic state-change alerts (`Closed ↔ Open`).
- **CVE Vulnerability Auditor**: Flags insecure protocols and known vulnerable service versions (e.g., OpenSSH, Apache).
- **Rogue Device Detection**: Whitelist trusted devices and receive instant intrusion alerts for unknown hosts.
- **DNS Hijacking Protection**: Compares local DNS resolution directly against public resolvers (`1.1.1.1` / `8.8.8.8`) over UDP port 53.
- **Router Security Auditor**: Checks gateway admin ports, UPnP exposure, and default login credentials.
- **Passive SSDP Sniffer**: Silently detects UPnP devices announcing on the network.
- **SNMP Diagnostics**: Built-in SNMP `sysDescr` query tool per device.

### 👥 People, Presence & Digital Well-Being
- **People & Presence Timeline**: Link devices to household or team members and track chronological arrival/departure logs.
- **Internet Access Limiter**: Pause and resume internet access with a single click to promote healthy digital habits.

### 📊 Monitoring, Utilities & Reporting
- **Live Dashboard**: Real-time CPU, RAM, and network bandwidth plots powered by PyQtGraph, plus device-level throughput counters.
- **Wi-Fi Analyzer & Speed Test**: Scan nearby wireless channels/signal strengths and run automated latency/speed benchmarks.
- **Remote Tools**: Wake-on-LAN (WOL) magic packets, SSH & RDP launchers, and built-in ICMP ping diagnostics.
- **Multi-Channel Alerts**: Desktop notifications plus asynchronous **Discord**, **Slack**, and **SMTP Email** alert integrations.
- **Professional Reports**: Export network inventories and audit summaries to **PDF**, **CSV**, and **HTML**.

### 🏢 Enterprise-Ready Architecture
- **Role-Based Access Control (RBAC)**: Built-in login system supporting **Admin**, **Operator**, and **Auditor** roles.
- **Dynamic Plugin System**: Drop custom Python plugins into the `plugins/` directory to extend the UI automatically.
- **Portable Packaging**: Includes a PyInstaller build script (`build_portable.py`) for standalone Windows distribution.

---

## 🛠️ Tech Stack

- **Language**: Python 3.12+
- **GUI Framework**: PySide6 (Qt6) & PyQtGraph
- **Database**: SQLite3 (WAL Mode)
- **Networking & System**: `psutil`, `scapy`, raw `socket` (SNMP, NetBIOS, SSDP, DNS)
- **Reporting & Logging**: `reportlab`, `loguru`, `plyer`

---

## 🚀 Getting Started

### Prerequisites
- Windows 10 or Windows 11
- Python 3.12 or higher

### Installation & Run
```bash
git clone https://github.com/bkmathannagan/NetWatch-Pro-.git
cd NetWatch-Pro-
pip install -r requirements.txt
python app.py
```

### Default Login Accounts
| Role | Username | Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin` | Full read/write access, scans, and settings |
| **Operator** | `operator` | `operator` | Run scans and diagnostics; settings locked |
| **Auditor** | `auditor` | `auditor` | Read-only monitoring and reporting |

---

## 👨‍💻 Author & Credits

- **Company**: [M Designs](https://mdesignsrmd.com/)
- **Developer**: B.K.Mathan Nagan MCA., ME.
