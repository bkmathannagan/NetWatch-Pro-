<div align="center">

# 🛡️ NetWatch Pro

### Professional Network Discovery, Real-Time Monitoring & Security Suite for Windows

[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PySide6](https://img.shields.io/badge/GUI-PySide6%20(Qt6)-41CD52?style=for-the-badge&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![SQLite](https://img.shields.io/badge/Database-SQLite%20WAL-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Developer](https://img.shields.io/badge/Developed%20by-M%20Designs-00C853?style=for-the-badge)](https://mdesignsrmd.com/)

*Zero Npcap required. Zero administrator rights required. Full LAN visibility, interactive topology mapping, vulnerability auditing, presence tracking, and real-time application traffic monitoring in one modern desktop suite.*

---

[Features](#-key-features) • [Architecture](#-architecture) • [Installation](#-getting-started) • [RBAC Roles](#-role-based-access-control-rbac) • [Plugins](#-plugin-development) • [Portable Build](#-building-a-portable-windows-executable) • [Author](#-author--credits)

</div>

---

## 🌟 Why NetWatch Pro?

Most network scanners either require low-level packet drivers (like Npcap/WinPcap) or lock essential diagnostics behind paid enterprise tiers. **NetWatch Pro** uses a **multi-layered fallback discovery engine** (multi-threaded ICMP sweep + Windows ARP table parsing + NetBIOS + UPnP/SSDP + raw UDP SNMP & DNS packets) so it runs cleanly on any standard Windows 10/11 PC right out of the box.

---

## ✨ Key Features

| Module | Capabilities |
| :--- | :--- |
| **🔍 Network Discovery** | Auto-detects active interfaces & subnets, sweeps `/24` ranges across 80 worker threads, pairs IPs with MACs via `arp -a`, and fingerprints 15+ device categories using an offline MAC OUI vendor database. |
| **🗺️ Interactive Topology Map** | Star-layout `QGraphicsView` canvas centered on your gateway router with drag-and-drop node persistence, custom floor-plan blueprint overlays, single-click device inspection, and high-res PNG export. |
| **🕵️‍♂️ Activity & App Monitor** | Real-time local process network monitor classifying active sockets into **Web Browsing**, **Streaming** (YouTube, Netflix, Spotify), **Gaming** (Steam, Valorant, Minecraft), **Messaging** (WhatsApp, Discord, Telegram), **Video Conferencing** (Zoom, Teams), and **File Sync** (OneDrive, Dropbox, Google Drive). |
| **🔌 Port Scanner & Differ** | Multi-threaded TCP port scanner with HTTP `<title>` banner grabbing, risk scoring, and automatic `PortHistory` diffing that raises alerts whenever ports transition (`Closed ↔ Open`). |
| **🛡️ Security Auditing Suite** | Includes **CVE Version Auditing**, **Rogue Device Detection** (whitelist/untrusted host alerts), **DNS Hijacking Protection** (direct UDP port 53 checks against `1.1.1.1` & `8.8.8.8`), **Router Security Auditor** (UPnP & default credential checks), **Passive SSDP Sniffer**, and **SNMP `sysDescr` Diagnostics**. |
| **👥 People & Presence** | Create family or team member profiles, link devices to people, view chronological Arrival/Departure timelines, and toggle **One-Click Internet Access Limiting (Focus Time)**. |
| **📊 Live Telemetry & Tools** | Real-time CPU, RAM, and bandwidth PyQtGraph charts, device-level throughput counters, Windows **Wi-Fi Analyzer** (`netsh wlan`), **Speed Test** benchmarks, and **Remote Tools** (Wake-on-LAN, SSH, RDP, ICMP diagnostics). |
| **🔔 Multi-Channel Alerts** | Native Windows desktop notifications plus asynchronous background dispatchers for **Discord Webhooks**, **Slack Webhooks**, and **SMTP TLS Email**. |
| **📋 Reporting & Themes** | Export full network inventories and audit summaries to **PDF**, **CSV**, and **HTML** with instant **Dark / Light** theme switching. |
| **🧩 Enterprise Extensions** | Built-in **Role-Based Access Control (Admin / Operator / Auditor)**, dynamic **Plugin Architecture**, custom **Subnet Grouping**, and a **PyInstaller** portable packager. |

---

## 🏗️ Architecture

```mermaid
flowchart TB
    UI["PySide6 Desktop UI (Dark & Light Themes)"]
    RBAC["Login & RBAC Controller (Admin / Operator / Auditor)"]
    DB[("SQLite3 Database (WAL Mode)")]

    subgraph Workers["Background Services & QThreads"]
        SCAN["Discovery Engine (ICMP, ARP, NetBIOS, SSDP, SNMP)"]
        PING["Live Ping Monitor & Presence Tracker"]
        ACT["Activity & Process Socket Monitor (psutil)"]
        SYS["System & Bandwidth Monitor"]
        SEC["Security Suite (CVE, DNS Hijack, Router Audit, Anomaly, Passive SSDP)"]
        ALRT["Alert Notifier (Desktop, Discord, Slack, SMTP)"]
    end

    PLUG["Dynamic Plugin Manager (plugins/)"]

    RBAC --> UI
    UI <--> DB
    UI <--> Workers
    UI <--> PLUG
    Workers --> DB
    DB --> ALRT
```

---

## 📁 Project Structure

```text
NetWatch Pro/
├── app.py                          # Application entry point & lifecycle bootstrap
├── build_portable.py               # PyInstaller portable Windows executable builder
├── requirements.txt                # Python package dependencies
├── config/
│   └── settings.py                 # JSON configuration serializer
├── database/
│   └── db_manager.py               # Thread-safe SQLite WAL manager & schema migrations
├── services/
│   ├── activity_monitor.py         # Real-time local process & socket classifier
│   └── sys_monitor.py              # Live CPU, RAM & global bandwidth monitor
├── modules/
│   ├── alerts/
│   │   ├── alert_notifier.py       # Async Discord, Slack & SMTP TLS alert dispatcher
│   │   └── manager.py              # Native OS desktop notifications
│   ├── discovery/
│   │   ├── scanner.py              # ICMP sweep, ARP parser, NetBIOS, SSDP & SNMP client
│   │   ├── fingerprint.py          # Offline MAC OUI vendor DB & device classifier
│   │   └── scanner_scheduler.py    # Scheduled background scans, DNS & router audits
│   ├── monitoring/
│   │   └── ping_monitor.py         # Live device availability & presence event tracker
│   ├── plugins/
│   │   ├── base.py                 # Abstract BasePlugin interface
│   │   └── plugin_manager.py       # Dynamic plugin loader
│   ├── reports/
│   │   └── generator.py            # PDF (ReportLab), CSV & HTML report exporters
│   ├── scanning/
│   │   └── port_scanner.py         # Parallel TCP port scanner & HTTP title grabber
│   ├── security/
│   │   ├── analyzer.py             # Device security score calculator
│   │   ├── anomaly_detector.py     # Rogue device & ARP/flapping anomaly engine
│   │   ├── cve_auditor.py          # Service banner CVE heuristic checker
│   │   ├── dns_checker.py          # Direct UDP port 53 DNS hijacking verifier
│   │   ├── passive_sniffer.py      # Multicast SSDP passive discovery listener
│   │   └── router_auditor.py       # Gateway port, UPnP & default credential auditor
│   └── updates/
│       └── updater.py              # Background release update checker
├── plugins/
│   └── port_checker.py             # Reference sample plugin
└── ui/
    ├── main_window.py              # Sidebar navigation shell & RBAC enforcement
    ├── themes.py                   # Dark & Light QSS stylesheets
    ├── dashboard/
    │   └── dashboard_page.py       # Executive overview & live PyQtGraph charts
    ├── dialogs/
    │   └── login_dialog.py         # Pre-launch authentication modal
    └── widgets/
        ├── activity_page.py        # Real-time Activity & Application Monitor
        ├── alerts_page.py          # Security alerts timeline & resolution panel
        ├── device_detail_dialog.py # Per-device latency chart, bandwidth, SNMP & limits
        ├── device_list_page.py     # Searchable inventory grid & subnet filter
        ├── plugins_page.py         # Mounted dynamic plugin canvases
        ├── port_scanner_page.py    # Port range scanner & state-change differ
        ├── presence_page.py        # People profiles & arrival/departure timeline
        ├── remote_tools_page.py    # Wake-on-LAN, SSH, RDP & ping terminal
        ├── reports_page.py         # Report builder & exporter UI
        ├── settings_page.py        # Theme, subnet, polling & webhook/SMTP settings
        ├── speed_test_page.py      # Latency/speed gauges & test history
        ├── topology_map_page.py    # Interactive draggable network map & floor plans
        └── wifi_analyzer_page.py   # Nearby Wi-Fi SSIDs & channel strength chart
```

---

## 🚀 Getting Started

### Prerequisites
- **OS**: Windows 10 or Windows 11
- **Python**: Python **3.12+**

### Installation & Launch
```bash
# 1. Clone the repository
git clone https://github.com/bkmathannagan/NetWatch-Pro-.git
cd NetWatch-Pro-

# 2. (Recommended) Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run NetWatch Pro
python app.py
```

---

## 🔐 Role-Based Access Control (RBAC)

NetWatch Pro launches with a built-in login dialog backed by SQLite. Three default accounts are provisioned automatically on first run:

| Role | Username | Password | Discovery & Scans | Diagnostics & Remote Tools | Settings, Webhooks & Whitelisting |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Admin** | `admin` | `admin` | ✅ Full | ✅ Full | ✅ Full |
| **Operator** | `operator` | `operator` | ✅ Allowed | ✅ Allowed | 🔒 Locked |
| **Auditor** | `auditor` | `auditor` | 👁️ Read-Only | 🔒 Locked | 🔒 Locked |

---

## 🔔 Configuring Alert Integrations

Navigate to **⚙ Settings → Alert Integrations (Premium)** to enable automated external notifications whenever security anomalies, rogue devices, DNS hijacks, or port changes occur:

- **Discord**: Paste a Discord Channel Webhook URL (`https://discord.com/api/webhooks/...`).
- **Slack**: Paste a Slack Incoming Webhook URL (`https://hooks.slack.com/services/...`).
- **SMTP Email**: Enter your outbound server (e.g. `smtp.gmail.com`), port (`587` / `465`), credentials, and recipient email address.

All notifications are sent asynchronously on background threads so the desktop UI never freezes.

---

## 🧩 Plugin Development

Extend NetWatch Pro by dropping any Python file into the `plugins/` directory that subclasses `BasePlugin` from `modules/plugins/base.py`:

```python
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel
from modules.plugins.base import BasePlugin

class MyCustomPlugin(BasePlugin):
    def get_name(self) -> str:
        return "My Custom Tool"

    def get_description(self) -> str:
        return "A custom diagnostic module mounted in NetWatch Pro."

    def get_widget(self, parent=None) -> QWidget:
        widget = QWidget(parent)
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Hello from My Custom Plugin!"))
        return widget
```

Restart the app and your plugin will automatically appear under the **🧩 Plugins** tab. See [`plugins/port_checker.py`](plugins/port_checker.py) for a complete threaded example.

---

## 📦 Building a Portable Windows Executable

Package NetWatch Pro into a standalone Windows folder (`./dist/NetWatchPro/NetWatchPro.exe`) using the included PyInstaller script:

```bash
pip install pyinstaller
python build_portable.py
```

---

## ℹ️ Network Monitoring Notes & Limitations

- **No Npcap / No Admin Needed**: Standard LAN discovery, ARP resolution, port scanning, SNMP/DNS/Router auditing, and local user-process activity monitoring work without elevated privileges.
- **Switched LAN Visibility**: On a standard switched home or office network, detailed per-application traffic (such as active browser processes or streaming apps) is visible for the **local host machine** running NetWatch Pro. Monitoring detailed application activity on *other* LAN devices requires a gateway/router tap, switch port mirroring (SPAN), or running an agent on those endpoints.

---

## 👨‍💻 Author & Credits

- **Company**: [M Designs](https://mdesignsrmd.com/)
- **Developer**: **B.K.Mathan Nagan** *MCA., ME.*
- **Repository**: [github.com/bkmathannagan/NetWatch-Pro-](https://github.com/bkmathannagan/NetWatch-Pro-)

---

<div align="center">
  <sub>Built with ❤️ by <a href="https://mdesignsrmd.com/">M Designs</a></sub>
</div>
