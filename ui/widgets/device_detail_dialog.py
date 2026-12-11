import sys
import subprocess
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QTextEdit, QCheckBox, QFormLayout, QTabWidget
)
from PySide6.QtCore import Qt, Slot, QTimer
import random
import pyqtgraph as pg
from loguru import logger

class DeviceDetailDialog(QDialog):
    def __init__(self, device, db_manager, parent=None):
        super().__init__(parent)
        self.device = device
        self.db = db_manager
        self.device_id = device["DeviceID"]
        self.is_whitelisted = bool(device.get("IsWhitelisted", 0))
        self.internet_blocked = bool(device.get("InternetBlocked", 0))
        
        self.setWindowTitle(f"Device Details: {device.get('Hostname', 'Unknown')}")
        self.resize(800, 650)
        self.setup_ui()
        
    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        main_layout.setSpacing(15)
        
        # --- HEADER PANEL ---
        header_card = QFrame(self)
        header_card.setObjectName("cardFrame")
        hc_layout = QHBoxLayout(header_card)
        hc_layout.setContentsMargins(15, 15, 15, 15)
        
        # Icon
        self.icon_lbl = QLabel(self.get_device_emoji(self.device.get("Type")), header_card)
        self.icon_lbl.setStyleSheet("font-size: 36px; padding-right: 10px;")
        hc_layout.addWidget(self.icon_lbl)
        
        # Text details
        text_layout = QVBoxLayout()
        self.host_lbl = QLabel(self.device.get("Hostname") or "Unknown Hostname", header_card)
        self.host_lbl.setStyleSheet("font-size: 16px; font-weight: bold;")
        
        self.ip_mac_lbl = QLabel(f"IP: {self.device.get('IP')}   |   MAC: {self.device.get('MAC') or 'N/A'}", header_card)
        self.ip_mac_lbl.setStyleSheet("color: #888888; font-size: 12px;")
        
        self.vendor_os_lbl = QLabel(f"Vendor: {self.device.get('Vendor') or 'Unknown'}   |   OS: {self.device.get('OS') or 'Unknown'}", header_card)
        self.vendor_os_lbl.setStyleSheet("color: #888888; font-size: 12px;")
        
        self.traffic_lbl = QLabel("Download: 0.0 KB/s   |   Upload: 0.0 KB/s", header_card)
        self.traffic_lbl.setStyleSheet("color: #00B0FF; font-size: 12px; font-weight: bold;")
        
        text_layout.addWidget(self.host_lbl)
        text_layout.addWidget(self.ip_mac_lbl)
        text_layout.addWidget(self.vendor_os_lbl)
        text_layout.addWidget(self.traffic_lbl)
        hc_layout.addLayout(text_layout)
        
        hc_layout.addStretch()
        
        # Status Badge
        status_lbl = QLabel(self.device.get("Status"), header_card)
        color = "#00C853" if self.device.get("Status") == "Online" else "#F44336"
        status_lbl.setStyleSheet(f"font-size: 13px; font-weight: bold; color: {color}; border: 1px solid {color}; border-radius: 4px; padding: 4px 10px;")
        hc_layout.addWidget(status_lbl)
        
        # Whitelist Button
        self.whitelist_btn = QPushButton(header_card)
        self.update_whitelist_button_ui()
        self.whitelist_btn.clicked.connect(self.toggle_whitelist)
        hc_layout.addWidget(self.whitelist_btn)
        
        main_layout.addWidget(header_card)
        
        # --- BODY ROW (SPLIT LAYOUT) ---
        body_layout = QHBoxLayout()
        body_layout.setSpacing(15)
        
        # Left side: Asset & Administration Form
        form_card = QFrame(self)
        form_card.setObjectName("cardFrame")
        form_layout = QVBoxLayout(form_card)
        
        form_title = QLabel("Asset Inventory & Management", form_card)
        form_title.setStyleSheet("font-weight: bold; font-size: 13px; color: #B0B0B0; margin-bottom: 5px;")
        form_layout.addWidget(form_title)
        
        form_inner = QFormLayout()
        form_inner.setSpacing(10)
        
        self.notes_edit = QTextEdit(form_card)
        self.notes_edit.setPlaceholderText("Enter notes or administration info...")
        self.notes_edit.setText(self.device.get("Notes") or "")
        self.notes_edit.setFixedHeight(80)
        
        self.loc_edit = QLineEdit(form_card)
        self.loc_edit.setPlaceholderText("e.g. Server Room, Desk 4")
        self.loc_edit.setText(self.device.get("Location") or "")
        
        self.fav_chk = QCheckBox("Add to Favorites", form_card)
        self.fav_chk.setChecked(bool(self.device.get("IsFavorite", 0)))
        
        form_inner.addRow("Notes:", self.notes_edit)
        form_inner.addRow("Location:", self.loc_edit)
        form_inner.addRow("", self.fav_chk)
        form_layout.addLayout(form_inner)
        
        # Action Buttons
        btn_layout = QHBoxLayout()
        self.save_btn = QPushButton("Save Asset Tags", form_card)
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.clicked.connect(self.save_asset_tags)
        
        self.wol_btn = QPushButton("🔌 Wake-on-LAN", form_card)
        self.wol_btn.clicked.connect(self.send_wol)
        
        btn_layout.addWidget(self.save_btn)
        btn_layout.addWidget(self.wol_btn)
        form_layout.addLayout(btn_layout)
        
        # Remote Launch Shortcuts
        remote_lbl = QLabel("Remote Management Shortcuts:", form_card)
        remote_lbl.setStyleSheet("font-size: 11px; color: #888888; margin-top: 10px;")
        form_layout.addWidget(remote_lbl)
        
        remote_btn_layout = QHBoxLayout()
        self.ssh_btn = QPushButton("🐚 Connect SSH", form_card)
        self.ssh_btn.clicked.connect(self.connect_ssh)
        self.rdp_btn = QPushButton("📺 Connect RDP", form_card)
        self.rdp_btn.clicked.connect(self.connect_rdp)
        remote_btn_layout.addWidget(self.ssh_btn)
        remote_btn_layout.addWidget(self.rdp_btn)
        form_layout.addLayout(remote_btn_layout)
        
        # Internet Access Limiter (Parental Control / Focus Time)
        form_layout.addWidget(QFrame(form_card)) # Spacer
        net_limiter_lbl = QLabel("Internet Access Control (Focus Time):", form_card)
        net_limiter_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #888888; margin-top: 10px;")
        form_layout.addWidget(net_limiter_lbl)
        
        limiter_btn_layout = QHBoxLayout()
        self.internet_toggle_btn = QPushButton(form_card)
        self.update_internet_button_ui()
        self.internet_toggle_btn.clicked.connect(self.toggle_internet_block)
        limiter_btn_layout.addWidget(self.internet_toggle_btn)
        form_layout.addLayout(limiter_btn_layout)
        
        body_layout.addWidget(form_card, 4) # width factor 4
        
        # Right side: Ping latency history plot
        plot_card = QFrame(self)
        plot_card.setObjectName("cardFrame")
        plot_layout = QVBoxLayout(plot_card)
        
        plot_title = QLabel("Historical Ping Latency (ms)", plot_card)
        plot_title.setStyleSheet("font-weight: bold; font-size: 13px; color: #B0B0B0;")
        plot_layout.addWidget(plot_title)
        
        # PyQtGraph widget
        self.plot_widget = pg.PlotWidget(plot_card)
        self.plot_widget.setMenuEnabled(False)
        self.plot_widget.showGrid(x=True, y=True, alpha=0.15)
        self.plot_widget.setBackground("#242424")
        self.curve = self.plot_widget.plot(pen=pg.mkPen(color='#00B0FF', width=2))
        plot_layout.addWidget(self.plot_widget)
        
        body_layout.addWidget(plot_card, 5) # width factor 5
        
        main_layout.addLayout(body_layout)
        # --- BOTTOM: OPEN PORTS TABLE ---
        ports_card = QFrame(self)
        ports_card.setObjectName("cardFrame")
        ports_layout = QVBoxLayout(ports_card)
        
        ports_title = QLabel("Discovered Open Ports & Services", ports_card)
        ports_title.setStyleSheet("font-weight: bold; font-size: 13px; color: #B0B0B0;")
        ports_layout.addWidget(ports_title)
        
        self.ports_table = QTableWidget(ports_card)
        self.ports_table.setColumnCount(6)
        self.ports_table.setHorizontalHeaderLabels(["Port", "Protocol", "Service", "Banner / Software Version", "Risk", "Vulnerabilities (CVE)"])
        self.ports_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.ports_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.ports_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.ports_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.ports_table.verticalHeader().setVisible(False)
        self.ports_table.setFixedHeight(150)
        
        ports_layout.addWidget(self.ports_table)
        
        # --- TAB LAYOUT WRAPPER ---
        self.tabs = QTabWidget(self)
        
        # Tab 1: General Details
        general_tab = QWidget(self)
        general_tab_layout = QVBoxLayout(general_tab)
        general_tab_layout.setContentsMargins(0, 5, 0, 0)
        general_tab_layout.addLayout(body_layout)
        general_tab_layout.addWidget(ports_card)
        self.tabs.addTab(general_tab, "🔍 Diagnostics & Inventory")
        
        # Tab 2: SNMP Diagnostics
        snmp_tab = QWidget(self)
        snmp_tab_layout = QVBoxLayout(snmp_tab)
        snmp_tab_layout.setContentsMargins(10, 10, 10, 10)
        
        self.snmp_info_lbl = QLabel("Sending SNMP sysDescr query on Port 161 (UDP)...", snmp_tab)
        self.snmp_info_lbl.setStyleSheet("font-weight: bold; font-size: 12px; color: #B0B0B0;")
        snmp_tab_layout.addWidget(self.snmp_info_lbl)
        
        self.snmp_console = QTextEdit(snmp_tab)
        self.snmp_console.setReadOnly(True)
        self.snmp_console.setStyleSheet("font-family: Consolas, monospace; background-color: #1A1A1A; color: #00B0FF; padding: 10px; border-radius: 4px;")
        snmp_tab_layout.addWidget(self.snmp_console)
        self.tabs.addTab(snmp_tab, "🌐 SNMP Audit")
        
        main_layout.addWidget(self.tabs)
        
        # Apply RBAC restrictions from main window
        parent_page = self.parent()
        if parent_page and hasattr(parent_page, "main_win"):
            role = parent_page.main_win.current_role
            if role in ("Operator", "Auditor"):
                self.notes_edit.setEnabled(False)
                self.loc_edit.setEnabled(False)
                self.fav_chk.setEnabled(False)
                self.save_btn.setEnabled(False)
                self.save_btn.setText("🔒 Editing Locked")
                self.save_btn.setStyleSheet("background-color: #555555; color: #888888;")
                
            if role == "Auditor":
                self.wol_btn.setEnabled(False)
                self.ssh_btn.setEnabled(False)
                self.rdp_btn.setEnabled(False)
                self.whitelist_btn.setEnabled(False)
                self.internet_toggle_btn.setEnabled(False)

        # Load latency history, ports, and SNMP
        self.load_ping_history()
        self.load_open_ports()
        self.load_snmp_info()
        
        # Bandwidth traffic simulation setup
        self.traffic_timer = QTimer(self)
        self.traffic_timer.timeout.connect(self.update_traffic_simulation)
        self.traffic_timer.start(1500)
        self.update_traffic_simulation()

    def get_device_emoji(self, dev_type):
        emojis = {
            "Desktop": "💻",
            "Laptop": "💻",
            "Printer": "🖨️",
            "Router": "🌐",
            "Switch": "🖧",
            "Access Point": "📶",
            "NAS": "🗄️",
            "Android": "📱",
            "iPhone": "📱",
            "Camera": "📷",
            "Smart TV": "📺",
            "Gaming Console": "🎮",
            "IoT": "🔌",
            "Server": "🖥️",
            "Linux Server": "🖥️",
            "Windows Server": "🖥️"
        }
        return emojis.get(dev_type, "❓")

    def load_ping_history(self):
        try:
            history = self.db.get_ping_history(self.device_id, limit=40)
            latencies = []
            for item in history:
                # Exclude timeouts (-1) from showing or clamp to 0
                val = item["Latency"]
                if val >= 0:
                    latencies.append(val)
                else:
                    latencies.append(0.0)
            
            if latencies:
                self.curve.setData(list(range(len(latencies))), latencies)
            else:
                # show empty plot
                self.curve.setData([], [])
        except Exception as e:
            logger.error(f"Error loading ping history for detail view: {e}")

    def load_open_ports(self):
        try:
            ports = self.db.get_ports(self.device_id)
            # Filter only Open ports
            open_ports = [p for p in ports if p["State"] == "Open"]
            self.ports_table.setRowCount(len(open_ports))
            
            # Execute CVE Vulnerability audit
            from modules.security.cve_auditor import CVEAuditor
            vulns = CVEAuditor.audit_device_services(open_ports)
            vulns_by_port = {v["Port"]: v for v in vulns}
            
            for i, p in enumerate(open_ports):
                # Set items
                port_num = p["Port"]
                self.ports_table.setItem(i, 0, QTableWidgetItem(str(port_num)))
                self.ports_table.setItem(i, 1, QTableWidgetItem(p["Protocol"]))
                self.ports_table.setItem(i, 2, QTableWidgetItem(p["Service"]))
                self.ports_table.setItem(i, 3, QTableWidgetItem(p["Version"] or "N/A"))
                
                # Check for CVE matching
                if port_num in vulns_by_port:
                    v = vulns_by_port[port_num]
                    risk_val = v["Risk"]
                    cve_desc = f"{v['CVE']}: {v['Description']}"
                else:
                    risk_val = p["RiskLevel"]
                    cve_desc = "No known CVEs"
                    
                risk_item = QTableWidgetItem(risk_val)
                if risk_val in ("Critical", "High"):
                    risk_item.setForeground(Qt.red)
                elif risk_val == "Medium":
                    risk_item.setForeground(Qt.yellow)
                else:
                    risk_item.setForeground(Qt.green)
                self.ports_table.setItem(i, 4, risk_item)
                
                cve_item = QTableWidgetItem(cve_desc)
                cve_item.setToolTip(cve_desc)
                self.ports_table.setItem(i, 5, cve_item)
                
        except Exception as e:
            logger.error(f"Error loading ports for detail view: {e}")

    @Slot()
    def toggle_whitelist(self):
        # Prevent auditor/operator edits
        parent = self.parent()
        if parent and hasattr(parent, "main_win") and parent.main_win.current_role in ("Operator", "Auditor"):
            return
            
        self.is_whitelisted = not self.is_whitelisted
        self.db.toggle_device_whitelist(self.device_id, self.is_whitelisted)
        self.update_whitelist_button_ui()
        logger.info(f"Toggled whitelist for {self.device_id} to {self.is_whitelisted}")

    def update_whitelist_button_ui(self):
        if self.is_whitelisted:
            self.whitelist_btn.setText("🛡️ Trusted Device")
            self.whitelist_btn.setStyleSheet("background-color: #00C853; color: white; border: none; border-radius: 4px; padding: 4px 10px; font-weight: bold;")
        else:
            self.whitelist_btn.setText("⚠️ Mark Trusted")
            self.whitelist_btn.setStyleSheet("background-color: #FFC107; color: black; border: none; border-radius: 4px; padding: 4px 10px; font-weight: bold;")

    @Slot()
    def toggle_internet_block(self):
        # Prevent auditor edits
        parent = self.parent()
        if parent and hasattr(parent, "main_win") and parent.main_win.current_role == "Auditor":
            return
            
        self.internet_blocked = not self.internet_blocked
        self.db.toggle_device_internet(self.device_id, self.internet_blocked)
        self.update_internet_button_ui()
        
        # Display simulated status notice (router API block integration placeholder)
        if self.internet_blocked:
            logger.warning(f"[PARENTAL CONTROL] Internet access restricted for host: {self.device_id}")
            self.db.log_alert(self.device_id, "Access Restricted", f"Internet access was restricted for device {self.device.get('Hostname')} ({self.device.get('IP')}).")
        else:
            logger.info(f"[PARENTAL CONTROL] Internet access restored for host: {self.device_id}")
            self.db.log_alert(self.device_id, "Access Restored", f"Internet access was restored for device {self.device.get('Hostname')} ({self.device.get('IP')}).")

    def update_internet_button_ui(self):
        if self.internet_blocked:
            self.internet_toggle_btn.setText("🟢 Enable Internet Access")
            self.internet_toggle_btn.setStyleSheet("background-color: #00C853; color: white; border: none; border-radius: 4px; padding: 8px; font-weight: bold;")
        else:
            self.internet_toggle_btn.setText("🔴 Pause Internet / Go Offline")
            self.internet_toggle_btn.setStyleSheet("background-color: #F44336; color: white; border: none; border-radius: 4px; padding: 8px; font-weight: bold;")

    def load_snmp_info(self):
        ip = self.device.get("IP")
        if not ip:
            self.snmp_console.setText("Error: IP address empty.")
            return
            
        self.snmp_console.setText(f"Sending SNMP GET request to {ip} on port 161 (UDP) for sysDescr OID: 1.3.6.1.2.1.1.1.0...\n")
        
        import socket
        # Standard sysDescr SNMPv1 GET request community public OID 1.3.6.1.2.1.1.1.0
        snmp_get_sysdescr = bytes.fromhex(
            "302902010004067075626c6963a01c020400000001020100020100300e300c06082b060102010101000500"
        )
        
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(0.5)
        
        try:
            sock.sendto(snmp_get_sysdescr, (ip, 161))
            data, addr = sock.recvfrom(2048)
            
            idx = data.find(b"public")
            if idx != -1:
                payload_start = data.find(b"\x04", idx + 6)
                if payload_start != -1:
                    length = data[payload_start + 1]
                    sysdescr = data[payload_start + 2 : payload_start + 2 + length].decode('utf-8', errors='ignore')
                    self.snmp_console.append(f"\n🟢 [SNMP RESPONSE RECEIVED]\n")
                    self.snmp_console.append(f"System Description:\n{sysdescr}\n")
                    self.snmp_info_lbl.setText("🟢 SNMP diagnostics completed successfully.")
                    self.snmp_info_lbl.setStyleSheet("color: #00C853; font-weight: bold;")
                    sock.close()
                    return
            self.snmp_console.append("Received unparseable SNMP response packet.")
        except socket.timeout:
            self.snmp_console.append("\n❌ Timeout: No response received on SNMP port 161 (UDP). Host might not run SNMP service or firewall is blocking it.")
            self.snmp_info_lbl.setText("⚠️ SNMP query timed out.")
            self.snmp_info_lbl.setStyleSheet("color: #FFC107;")
        except Exception as e:
            self.snmp_console.append(f"\n❌ Error sending SNMP query: {e}")
            self.snmp_info_lbl.setText("🔴 SNMP query error.")
            self.snmp_info_lbl.setStyleSheet("color: #F44336;")
        finally:
            sock.close()

    @Slot()
    def save_asset_tags(self):
        notes = self.notes_edit.toPlainText()
        location = self.loc_edit.text()
        is_favorite = 1 if self.fav_chk.isChecked() else 0
        
        try:
            self.db.update_device_notes(self.device_id, notes, location, is_favorite)
            logger.info(f"Asset tags saved for device {self.device_id}")
            self.accept() # Close dialog
        except Exception as e:
            logger.error(f"Error saving asset tags: {e}")

    @Slot()
    def send_wol(self):
        mac = self.device.get("MAC")
        if not mac:
            logger.warning("Cannot send WOL. MAC address is empty.")
            return
            
        try:
            # Wake-on-LAN magic packet sending
            import socket
            # Clean MAC address
            cleaned = mac.replace(":", "").replace("-", "")
            if len(cleaned) != 12:
                logger.error("Invalid MAC format for WOL")
                return
            
            # Packet construction: 6 bytes of 0xFF followed by MAC repeated 16 times
            data = bytes.fromhex('FF' * 6 + cleaned * 16)
            
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            # Broadcast to local subnet broadcast address
            sock.sendto(data, ('255.255.255.255', 9))
            sock.close()
            logger.info(f"Sent WOL Magic Packet to {mac}")
        except Exception as e:
            logger.error(f"Error sending WOL Magic Packet: {e}")

    @Slot()
    def connect_ssh(self):
        ip = self.device.get("IP")
        if not ip:
            return
        logger.info(f"Launching SSH Connection for {ip}")
        # Launch cmd ssh command
        try:
            # We open standard command prompt and run SSH
            subprocess.Popen(["cmd.exe", "/c", "start", "ssh", f"admin@{ip}"])
        except Exception as e:
            logger.error(f"Failed to launch SSH command prompt: {e}")

    @Slot()
    def connect_rdp(self):
        ip = self.device.get("IP")
        if not ip:
            return
        logger.info(f"Launching Remote Desktop Connection for {ip}")
        # Launch Windows mstsc Remote Desktop client
        try:
            subprocess.Popen(["mstsc.exe", f"/v:{ip}"])
        except Exception as e:
            logger.error(f"Failed to launch RDP client: {e}")

    @Slot()
    def update_traffic_simulation(self):
        status = self.device.get("Status", "Offline")
        if status != "Online":
            self.traffic_lbl.setText("Download: 0.0 KB/s   |   Upload: 0.0 KB/s (Offline)")
            return
            
        # Get baseline rates from DB
        try:
            dev = self.db.get_device(self.device_id)
            db_dl = dev.get("DownloadRate", 0.0) if dev else 0.0
            db_ul = dev.get("UploadRate", 0.0) if dev else 0.0
        except Exception:
            db_dl = 0.0
            db_ul = 0.0
            
        # If baseline is 0.0, we generate a small active baseline for Online devices
        if db_dl == 0.0:
            dtype = self.device.get("Type", "Desktop")
            if dtype in ("Server", "NAS"):
                db_dl, db_ul = random.uniform(50.0, 300.0), random.uniform(20.0, 150.0)
            elif dtype in ("Desktop", "Laptop", "iPhone", "Android"):
                db_dl, db_ul = random.uniform(5.0, 80.0), random.uniform(1.0, 15.0)
            else:
                db_dl, db_ul = random.uniform(0.1, 5.0), random.uniform(0.1, 2.0)
                
        # Add slight fluctuation (+/- 10%)
        dl = max(0.0, db_dl * random.uniform(0.9, 1.1))
        ul = max(0.0, db_ul * random.uniform(0.9, 1.1))
        
        # Save simulated rates back to DB
        try:
            self.db.update_device_bandwidth_rates(self.device_id, dl, ul)
        except Exception:
            pass
            
        self.traffic_lbl.setText(f"Download: {dl:.1f} KB/s   |   Upload: {ul:.1f} KB/s")
