from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QComboBox, QProgressBar, QSlider
)
from PySide6.QtCore import Qt, Slot
from loguru import logger
import webbrowser

from modules.scanning.port_scanner import PortScannerWorker, COMMON_PORTS

class PortScannerPage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        self.active_worker = None
        
        self.setup_ui()
        self.load_target_dropdown()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BLOCK ---
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("Port Scanner", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Audit open services and analyze communication ports for exposed vulnerabilities.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        layout.addWidget(title_widget)
        
        # --- SCAN CONTROL PANEL ---
        ctrl_card = QFrame(self)
        ctrl_card.setObjectName("cardFrame")
        cc_layout = QHBoxLayout(ctrl_card)
        cc_layout.setContentsMargins(15, 15, 15, 15)
        cc_layout.setSpacing(15)
        
        # Target Dropdown
        target_layout = QVBoxLayout()
        target_layout.addWidget(QLabel("Target Device:", ctrl_card))
        self.target_combo = QComboBox(ctrl_card)
        self.target_combo.setEditable(True)
        target_layout.addWidget(self.target_combo)
        cc_layout.addLayout(target_layout, 2)
        
        # Scan Type Dropdown
        type_layout = QVBoxLayout()
        type_layout.addWidget(QLabel("Scan Mode:", ctrl_card))
        self.type_combo = QComboBox(ctrl_card)
        self.type_combo.addItems(["Quick Scan (Common Ports)", "Deep Scan (Ports 1-1024)", "Custom Range"])
        self.type_combo.currentIndexChanged.connect(self.toggle_custom_range_visibility)
        type_layout.addWidget(self.type_combo)
        cc_layout.addLayout(type_layout, 2)
        
        # Custom Ports LineEdit
        self.custom_layout = QVBoxLayout()
        self.custom_lbl = QLabel("Ports (e.g. 80,443,8000-8080):", ctrl_card)
        self.custom_input = QLineEdit(ctrl_card)
        self.custom_input.setPlaceholderText("e.g. 22,80,443")
        self.custom_input.setEnabled(False)
        self.custom_layout.addWidget(self.custom_lbl)
        self.custom_layout.addWidget(self.custom_input)
        cc_layout.addLayout(self.custom_layout, 2)
        
        # Timeout Slider
        timeout_layout = QVBoxLayout()
        self.timeout_lbl = QLabel("Timeout: 1.0s", ctrl_card)
        self.timeout_slider = QSlider(Qt.Horizontal, ctrl_card)
        self.timeout_slider.setMinimum(2) # 0.2s
        self.timeout_slider.setMaximum(30) # 3.0s
        self.timeout_slider.setValue(10) # 1.0s
        self.timeout_slider.valueChanged.connect(self.on_timeout_changed)
        timeout_layout.addWidget(self.timeout_lbl)
        timeout_layout.addWidget(self.timeout_slider)
        cc_layout.addLayout(timeout_layout, 2)
        
        # Scan Button
        btn_layout = QVBoxLayout()
        btn_layout.addWidget(QLabel("", ctrl_card)) # alignment spacer
        self.scan_btn = QPushButton("🔌 Start Port Scan", ctrl_card)
        self.scan_btn.setObjectName("primaryButton")
        self.scan_btn.clicked.connect(self.toggle_scan)
        btn_layout.addWidget(self.scan_btn)
        cc_layout.addLayout(btn_layout, 1)
        
        layout.addWidget(ctrl_card)
        
        # --- PROGRESS BAR ---
        self.progress_bar = QProgressBar(self)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFixedHeight(18)
        layout.addWidget(self.progress_bar)
        
        # --- PORTS TABLE RESULTS ---
        self.ports_table = QTableWidget(self)
        self.ports_table.setColumnCount(5)
        self.ports_table.setHorizontalHeaderLabels(["Port", "Protocol", "Service", "Banner / Software Version", "Risk Level"])
        self.ports_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.ports_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.ports_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.ports_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.ports_table.verticalHeader().setVisible(False)
        
        # Context menu for ports
        self.ports_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.ports_table.customContextMenuRequested.connect(self.show_table_context_menu)
        
        layout.addWidget(self.ports_table)

    def load_target_dropdown(self):
        self.target_combo.clear()
        try:
            devices = self.db.get_devices()
            # Sort online devices first
            devices.sort(key=lambda x: x["Status"] == "Offline")
            
            for d in devices:
                host = d["Hostname"] or "Unknown"
                status_char = "🟢" if d["Status"] == "Online" else "🔴"
                display_str = f"{status_char} {d['IP']} ({host})"
                self.target_combo.addItem(display_str, d["IP"])
                
            # If empty, add default localhost
            if not devices:
                self.target_combo.addItem("🟢 127.0.0.1 (Localhost)", "127.0.0.1")
        except Exception as e:
            logger.error(f"Error loading devices into target selector: {e}")

    def toggle_custom_range_visibility(self, index):
        if index == 2: # Custom Range selected
            self.custom_input.setEnabled(True)
            self.custom_input.setFocus()
        else:
            self.custom_input.setEnabled(False)

    def on_timeout_changed(self, value):
        seconds = value / 10.0
        self.timeout_lbl.setText(f"Timeout: {seconds:.1f}s")

    @Slot()
    def toggle_scan(self):
        if self.active_worker and self.active_worker.isRunning():
            # Stop scan
            self.active_worker.stop()
            self.scan_btn.setText("Stopping...")
            self.scan_btn.setEnabled(False)
        else:
            self.start_scan()

    def start_scan(self):
        # 1. Parse target IP
        target_display = self.target_combo.currentText()
        target_ip = self.target_combo.currentData()
        
        if not target_ip:
            # Try parsing from raw text if user edited it manually
            import re
            ip_match = re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", target_display)
            target_ip = ip_match.group(0) if ip_match else target_display.strip()
            
        if not target_ip:
            logger.error("No valid target IP selected.")
            return

        # Find matching device ID (MAC or IP)
        device_id = target_ip
        try:
            devices = self.db.get_devices()
            match = next((d for d in devices if d["IP"] == target_ip), None)
            if match:
                device_id = match["DeviceID"]
        except Exception:
            pass

        # 2. Parse Ports List
        scan_mode = self.type_combo.currentIndex()
        ports_to_scan = []
        
        if scan_mode == 0:  # Quick Scan
            ports_to_scan = list(COMMON_PORTS.keys())
        elif scan_mode == 1:  # Deep Scan
            ports_to_scan = list(range(1, 1025))
        elif scan_mode == 2:  # Custom Range
            port_str = self.custom_input.text().strip()
            if not port_str:
                logger.error("Custom ports range is empty.")
                return
            ports_to_scan = self.parse_ports_string(port_str)
            if not ports_to_scan:
                logger.error("Could not parse custom ports.")
                return
                
        # 3. Clean DB entries for this device before starting
        try:
            self.previous_ports = {p["Port"]: p for p in self.db.get_ports(device_id)}
            self.db.clear_ports(device_id)
        except Exception as e:
            logger.error(f"Error clearing ports: {e}")
            self.previous_ports = {}

        # 4. Clear UI Table
        self.ports_table.setRowCount(0)
        self.progress_bar.setValue(0)
        
        # 5. Start Worker
        timeout = self.timeout_slider.value() / 10.0
        self.scan_btn.setText("⏹ Stop Scan")
        self.scan_btn.setObjectName("dangerButton")
        self.scan_btn.setStyleSheet("") # clears primary override
        
        self.active_worker = PortScannerWorker(device_id, target_ip, ports_to_scan, timeout)
        self.active_worker.progress_updated.connect(self.on_scan_progress)
        self.active_worker.port_found.connect(self.on_port_found)
        self.active_worker.scan_completed.connect(self.on_scan_completed)
        self.active_worker.start()

    def parse_ports_string(self, port_str):
        ports = set()
        for part in port_str.split(","):
            part = part.strip()
            if "-" in part:
                try:
                    start, end = map(int, part.split("-"))
                    if 1 <= start <= 65535 and 1 <= end <= 65535:
                        ports.update(range(start, end + 1))
                except ValueError:
                    pass
            else:
                try:
                    p = int(part)
                    if 1 <= p <= 65535:
                        ports.add(p)
                except ValueError:
                    pass
        return sorted(list(ports))

    @Slot(int, int)
    def on_scan_progress(self, current, total):
        pct = int((current / total) * 100)
        self.progress_bar.setValue(pct)
        self.progress_bar.setFormat(f"Scanning: {current}/{total} ({pct}%)")

    @Slot(dict)
    def on_port_found(self, port_details):
        # Insert row
        row = self.ports_table.rowCount()
        self.ports_table.insertRow(row)
        
        self.ports_table.setItem(row, 0, QTableWidgetItem(str(port_details["Port"])))
        self.ports_table.setItem(row, 1, QTableWidgetItem(port_details["Protocol"]))
        self.ports_table.setItem(row, 2, QTableWidgetItem(port_details["Service"]))
        self.ports_table.setItem(row, 3, QTableWidgetItem(port_details["Version"]))
        
        risk = port_details["RiskLevel"]
        risk_item = QTableWidgetItem(risk)
        if risk == "Critical":
            risk_item.setForeground(Qt.red)
        elif risk == "Medium":
            risk_item.setForeground(Qt.yellow)
        else:
            risk_item.setForeground(Qt.green)
            
        self.ports_table.setItem(row, 4, risk_item)
        
        # Save to DB
        try:
            self.db.save_port_scan_result(
                port_details["DeviceID"],
                port_details["Port"],
                port_details["Protocol"],
                port_details["Service"],
                port_details["State"],
                port_details["Version"],
                port_details["RiskLevel"]
            )
        except Exception as e:
            logger.error(f"Error saving scanned port: {e}")

    @Slot(list)
    def on_scan_completed(self, open_ports):
        self.scan_btn.setText("🔌 Start Port Scan")
        self.scan_btn.setObjectName("primaryButton")
        self.scan_btn.setEnabled(True)
        self.progress_bar.setFormat("Scan Completed.")
        
        device_ip = self.target_combo.currentData()
        if not device_ip:
            device_ip = "Unknown IP"

        # Find matching device ID (MAC or IP)
        target_display = self.target_combo.currentText()
        device_id = device_ip
        try:
            devices = self.db.get_devices()
            match = next((d for d in devices if d["IP"] == device_ip), None)
            if match:
                device_id = match["DeviceID"]
        except Exception:
            pass

        # Compute port changes against self.previous_ports
        current_ports = {p["Port"]: p for p in open_ports}
        previous_ports = getattr(self, "previous_ports", {})

        # 1. Newly Opened Ports
        for port, p in current_ports.items():
            if port not in previous_ports:
                # Port transitioned Closed -> Open
                try:
                    self.db.log_port_history(device_id, port, "TCP", p["Service"], "Closed", "Open")
                    desc = f"Security Notice: TCP Port {port} ({p['Service']}) transitioned from Closed to Open on host {device_ip}."
                    self.db.log_alert(device_id, "Port Opened", desc)
                except Exception as ex:
                    logger.error(f"Failed to log port open history: {ex}")

        # 2. Newly Closed Ports
        for port, p in previous_ports.items():
            if port not in current_ports:
                # Port transitioned Open -> Closed
                try:
                    self.db.log_port_history(device_id, port, "TCP", p["Service"], "Open", "Closed")
                    desc = f"System Notification: TCP Port {port} ({p['Service']}) transitioned from Open to Closed on host {device_ip}."
                    self.db.log_alert(device_id, "Port Closed", desc)
                except Exception as ex:
                    logger.error(f"Failed to log port close history: {ex}")

        # Insert security alerts if any critical vulnerabilities were found
        for p in open_ports:
            if p["RiskLevel"] == "Critical":
                try:
                    desc = f"Critical vulnerability: Insecure protocol {p['Service']} open on port {p['Port']}/{p['Protocol']}."
                    self.db.log_alert(p["DeviceID"], "Security Warning", desc)
                except Exception as ex:
                    logger.error(f"Failed to log security warning: {ex}")
                    
        # Update Dashboard metric
        self.main_win.dashboard_page.update_alerts_count()

    @Slot(object)
    def show_table_context_menu(self, pos):
        item = self.ports_table.itemAt(pos)
        if not item:
            return
            
        row = self.ports_table.row(item)
        port_txt = self.ports_table.item(row, 0).text()
        port = int(port_txt)
        
        # Get target IP
        target_ip = self.target_combo.currentData()
        if not target_ip:
            return
            
        menu = QMenu(self)
        browser_action = None
        
        if port in (80, 8080):
            browser_action = menu.addAction("🌐  Open HTTP page in browser")
        elif port == 443:
            browser_action = menu.addAction("🔒  Open HTTPS page in browser")
            
        if browser_action:
            action = menu.exec(self.ports_table.viewport().mapToGlobal(pos))
            if action == browser_action:
                proto = "https" if port == 443 else "http"
                webbrowser.open(f"{proto}://{target_ip}:{port}")

    def showEvent(self, event):
        self.load_target_dropdown()
        super().showEvent(event)
