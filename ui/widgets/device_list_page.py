from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QComboBox, QMenu
)
from PySide6.QtCore import Qt, QThread, Signal, Slot, QPoint
from PySide6.QtGui import QCursor
from loguru import logger
import subprocess

from modules.discovery.fingerprint import fingerprint_device
from ui.widgets.device_detail_dialog import DeviceDetailDialog

class ScanWorker(QThread):
    progress_msg = Signal(str)
    scan_completed = Signal(list)

    def __init__(self, scanner, db_manager, target_subnet=None):
        super().__init__()
        self.scanner = scanner
        self.db = db_manager
        self.target_subnet = target_subnet

    def run(self):
        self.progress_msg.emit("Sweeping subnet (ping sweep)...")
        # Step 1: Run ICMP ping sweep and read ARP tables
        results = self.scanner.scan_network()
        
        self.progress_msg.emit("Fingerprinting active devices...")
        scanned_ids = set()
        
        # Step 2: Fingerprint and save online devices
        for r in results:
            fingerprint = fingerprint_device(r)
            r["Vendor"] = fingerprint["Vendor"]
            r["Type"] = fingerprint["Type"]
            r["OS"] = fingerprint["OS"]
            r["Subnet"] = self.target_subnet or self.scanner.subnet
            
            dev_id = self.db.save_device(r)
            if dev_id:
                scanned_ids.add(dev_id)
        
        self.progress_msg.emit("Syncing offline statuses...")
        # Step 3: Set all other previously discovered devices to offline
        all_devices = self.db.get_devices()
        for d in all_devices:
            d_id = d["DeviceID"]
            if d_id not in scanned_ids and d.get("Status") == "Online":
                d["Status"] = "Offline"
                # Keep existing fields, just toggle status
                self.db.save_device(d)
                
                # Optionally trigger alert for going offline
                # Alert manager can be called here if needed
                self.db.log_alert(d_id, "Device Offline", f"Device {d.get('Hostname')} ({d.get('IP')}) became unresponsive during scan.")
                
        self.progress_msg.emit("Running security anomalies checks...")
        from modules.security.anomaly_detector import AnomalyDetector
        detector = AnomalyDetector(self.db)
        detector.run_checks()
        
        # Emit final list
        updated_list = self.db.get_devices()
        self.scan_completed.emit(updated_list)

class DeviceListPage(QWidget):
    def __init__(self, db_manager, scanner, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.scanner = scanner
        self.main_win = main_window
        
        self.setup_ui()
        self.load_devices()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BAR & CONTROLS ---
        header_layout = QHBoxLayout()
        
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("Network Discovery", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Search, filter, and audit all discovered assets on your subnet.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        header_layout.addWidget(title_widget)
        
        header_layout.addStretch()
        
        # Scan Button
        self.scan_btn = QPushButton("🔍 Scan Network Subnet", self)
        self.scan_btn.setObjectName("primaryButton")
        self.scan_btn.clicked.connect(self.start_network_scan)
        header_layout.addWidget(self.scan_btn)
        
        layout.addLayout(header_layout)
        
        # --- FILTER & SEARCH BAR ---
        filter_card = QFrame(self)
        filter_card.setObjectName("cardFrame")
        fc_layout = QHBoxLayout(filter_card)
        fc_layout.setContentsMargins(10, 10, 10, 10)
        fc_layout.setSpacing(10)
        
        # Search Box
        self.search_input = QLineEdit(filter_card)
        self.search_input.setPlaceholderText("Search IP, MAC, Hostname, Vendor, OS...")
        self.search_input.textChanged.connect(self.filter_changed)
        fc_layout.addWidget(self.search_input, 2) # Stretch 2
        
        # Subnet filter
        self.subnet_filter = QComboBox(filter_card)
        self.subnet_filter.currentIndexChanged.connect(self.filter_changed)
        fc_layout.addWidget(self.subnet_filter, 1) # Stretch 1
        
        # Type Filter
        self.type_filter = QComboBox(filter_card)
        self.type_filter.addItems([
            "All Device Types", "Desktop", "Laptop", "Router", "Switch", "Access Point",
            "NAS", "Mobile Phone (Android/iPhone)", "Printer", "Camera", "Smart TV", "IoT"
        ])
        self.type_filter.currentIndexChanged.connect(self.filter_changed)
        fc_layout.addWidget(self.type_filter, 1) # Stretch 1
        
        # Status Filter
        self.status_filter = QComboBox(filter_card)
        self.status_filter.addItems(["All Statuses", "Online Only", "Offline Only", "Favorites Only"])
        self.status_filter.currentIndexChanged.connect(self.filter_changed)
        fc_layout.addWidget(self.status_filter, 1) # Stretch 1
        
        layout.addWidget(filter_card)
        
        # --- TABLE INVENTORY ---
        self.device_table = QTableWidget(self)
        self.device_table.setColumnCount(9)
        self.device_table.setHorizontalHeaderLabels([
            "Status", "Hostname", "IP Address", "MAC Address", "Vendor", "Device Type", "OS", "Security Status", "Last Seen"
        ])
        self.device_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.device_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.device_table.verticalHeader().setVisible(False)
        self.device_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.device_table.setSelectionMode(QTableWidget.SingleSelection)
        self.device_table.doubleClicked.connect(self.on_row_double_clicked)
        
        # Context menu
        self.device_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.device_table.customContextMenuRequested.connect(self.show_context_menu)
        
        layout.addWidget(self.device_table)
        
        # Diagnostics/Progress footer
        self.footer_lbl = QLabel("Ready.", self)
        self.footer_lbl.setStyleSheet("color: #888888; font-size: 11px;")
        layout.addWidget(self.footer_lbl)

    def load_devices(self, filter_status=None, filter_type=None, search_query=None):
        try:
            # Query from database matching subnet
            selected_subnet = self.subnet_filter.currentData()
            devices = self.db.get_devices(search_query=search_query, filter_subnet=selected_subnet if selected_subnet else None)
            
            # Apply types/statuses memory filter to support GUI dropdowns
            filtered = []
            for d in devices:
                # 1. Type filter
                type_sel = self.type_filter.currentText()
                if type_sel != "All Device Types":
                    if type_sel == "Mobile Phone (Android/iPhone)":
                        if d["Type"] not in ("Android", "iPhone"):
                            continue
                    elif d["Type"] != type_sel:
                        continue
                        
                # 2. Status filter
                status_sel = self.status_filter.currentText()
                if status_sel == "Online Only" and d["Status"] != "Online":
                    continue
                elif status_sel == "Offline Only" and d["Status"] != "Offline":
                    continue
                elif status_sel == "Favorites Only" and not d.get("IsFavorite", 0):
                    continue
                    
                filtered.append(d)
                
            # Populate table
            self.device_table.setRowCount(len(filtered))
            for row_idx, d in enumerate(filtered):
                # Status
                status_char = "🟢" if d["Status"] == "Online" else "🔴"
                status_item = QTableWidgetItem(f"{status_char} {d['Status']}")
                status_item.setTextAlignment(Qt.AlignCenter)
                self.device_table.setItem(row_idx, 0, status_item)
                
                # Hostname
                host_str = d["Hostname"] or "N/A"
                if d.get("IsFavorite", 0):
                    host_str = "⭐ " + host_str
                self.device_table.setItem(row_idx, 1, QTableWidgetItem(host_str))
                
                # IP & MAC
                self.device_table.setItem(row_idx, 2, QTableWidgetItem(d["IP"]))
                self.device_table.setItem(row_idx, 3, QTableWidgetItem(d["MAC"] or "N/A"))
                
                # Vendor
                self.device_table.setItem(row_idx, 4, QTableWidgetItem(d["Vendor"] or "Unknown"))
                
                # Type & OS
                self.device_table.setItem(row_idx, 5, QTableWidgetItem(d["Type"] or "N/A"))
                self.device_table.setItem(row_idx, 6, QTableWidgetItem(d["OS"] or "N/A"))
                
                # Security Status (Trust/Whitelist)
                is_trusted = d.get("IsWhitelisted", 0)
                trust_lbl = "🛡️ Trusted" if is_trusted else "⚠️ Untrusted"
                trust_item = QTableWidgetItem(trust_lbl)
                if is_trusted:
                    trust_item.setForeground(QColor("#00C853"))
                else:
                    trust_item.setForeground(QColor("#FFC107"))
                self.device_table.setItem(row_idx, 7, trust_item)
                
                # Last Seen
                last_seen_str = d["LastSeen"].replace("T", " ")[:19] if d["LastSeen"] else "N/A"
                self.device_table.setItem(row_idx, 8, QTableWidgetItem(last_seen_str))
                
        except Exception as e:
            logger.error(f"Error loading devices into table: {e}")

    @Slot()
    def filter_changed(self):
        query = self.search_input.text().strip()
        self.load_devices(search_query=query if query else None)

    @Slot()
    def start_network_scan(self):
        self.scan_btn.setEnabled(False)
        self.scan_btn.setText("Scanning Subnet...")
        
        # Run targeted scan on selected subnet profile
        target_subnet = self.subnet_filter.currentData()
        
        self.scan_worker = ScanWorker(self.scanner, self.db, target_subnet)
        self.scan_worker.progress_msg.connect(self.update_scan_progress)
        self.scan_worker.scan_completed.connect(self.on_scan_completed)
        self.scan_worker.start()

    @Slot(str)
    def update_scan_progress(self, msg):
        self.footer_lbl.setText(msg)

    @Slot(list)
    def on_scan_completed(self, updated_list):
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText("🔍 Scan Network Subnet")
        self.footer_lbl.setText("Scan completed successfully.")
        
        # Refresh lists
        self.load_devices()
        # Refresh main window sidebar IP and gateway displays
        self.main_win.update_network_info()
        self.main_win.dashboard_page.update_devices_metrics()

    @Slot(object)
    def on_row_double_clicked(self, index):
        self.open_detail_dialog(index.row())

    def open_detail_dialog(self, row):
        # Retrieve IP or MAC of selected row
        ip_item = self.device_table.item(row, 2)
        if not ip_item:
            return
        ip = ip_item.text()
        
        # Query DB for full device details
        devices = self.db.get_devices()
        device = next((d for d in devices if d["IP"] == ip), None)
        
        if device:
            dialog = DeviceDetailDialog(device, self.db, self)
            if dialog.exec() == QDialog.Accepted:
                # Reload list to reflect any modified notes/favorites
                self.load_devices()

    @Slot(QPoint)
    def show_context_menu(self, pos):
        item = self.device_table.itemAt(pos)
        if not item:
            return
            
        row = self.device_table.row(item)
        ip_item = self.device_table.item(row, 2)
        if not ip_item:
            return
        ip = ip_item.text()
        
        # Get full device details
        devices = self.db.get_devices()
        device = next((d for d in devices if d["IP"] == ip), None)
        if not device:
            return
            
        menu = QMenu(self)
        view_action = menu.addAction("👁  View Details")
        fav_text = "⭐  Remove Favorite" if device.get("IsFavorite", 0) else "⭐  Add to Favorite"
        fav_action = menu.addAction(fav_text)
        
        menu.addSeparator()
        ssh_action = menu.addAction("🐚  SSH Connection")
        rdp_action = menu.addAction("📺  RDP Connection")
        
        action = menu.exec(self.device_table.viewport().mapToGlobal(pos))
        
        if action == view_action:
            self.open_detail_dialog(row)
        elif action == fav_action:
            new_fav = 0 if device.get("IsFavorite", 0) else 1
            self.db.update_device_notes(device["DeviceID"], device["Notes"] or "", device["Location"] or "", new_fav)
            self.load_devices()
        elif action == ssh_action:
            try:
                subprocess.Popen(["cmd.exe", "/c", "start", "ssh", f"admin@{ip}"])
            except Exception as e:
                logger.error(f"Failed to open SSH: {e}")
        elif action == rdp_action:
            try:
                subprocess.Popen(["mstsc.exe", f"/v:{ip}"])
            except Exception as e:
                logger.error(f"Failed to open RDP: {e}")

    def showEvent(self, event):
        self.load_subnet_filter()
        self.load_devices()
        super().showEvent(event)

    def load_subnet_filter(self):
        self.subnet_filter.blockSignals(True)
        self.subnet_filter.clear()
        self.subnet_filter.addItem("All Subnet Groups", "")
        
        try:
            subnets = self.db.get_subnets()
            for s in subnets:
                self.subnet_filter.addItem(f"Subnet: {s}", s)
        except Exception as e:
            logger.error(f"Error loading subnet filter: {e}")
            
        self.subnet_filter.blockSignals(False)
