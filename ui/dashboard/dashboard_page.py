import urllib.request
import json
from collections import deque
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame, QPushButton, QProgressBar
)
from PySide6.QtCore import Qt, QThread, Signal, Slot
import pyqtgraph as pg
from loguru import logger

class PublicIPWorker(QThread):
    info_fetched = Signal(str, str, str)  # ip, isp, country

    def run(self):
        try:
            # Fetch public IP details from ipinfo.io
            req = urllib.request.Request(
                "https://ipinfo.io/json", 
                headers={'User-Agent': 'Mozilla/5.0'}
            )
            with urllib.request.urlopen(req, timeout=4) as response:
                data = json.loads(response.read().decode())
                ip = data.get("ip", "N/A")
                org = data.get("org", "N/A")
                # Clean up ISP name
                isp = " ".join(org.split(" ")[1:]) if " " in org else org
                country = data.get("country", "N/A")
                self.info_fetched.emit(ip, isp, country)
        except Exception as e:
            logger.warning(f"Could not fetch public IP details: {e}")
            self.info_fetched.emit("Offline", "Unknown ISP", "N/A")

class DashboardPage(QWidget):
    def __init__(self, db_manager, scanner, sys_mon, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.scanner = scanner
        self.sys_mon = sys_mon
        self.main_win = main_window
        
        # Ring buffers for Live Graph (keep last 60 points)
        self.max_points = 60
        self.time_data = list(range(self.max_points))
        self.dl_data = deque([0.0] * self.max_points, maxlen=self.max_points)
        self.ul_data = deque([0.0] * self.max_points, maxlen=self.max_points)
        
        self.setup_ui()
        
        # Connect system metrics signal
        self.sys_mon.metrics_updated.connect(self.update_live_metrics)
        
        # Fetch public IP details asynchronously
        self.ip_worker = PublicIPWorker(self)
        self.ip_worker.info_fetched.connect(self.on_public_ip_fetched)
        self.ip_worker.start()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BLOCK ---
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("Dashboard Overview", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Real-time network usage, system load, and connectivity diagnostics.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        layout.addWidget(title_widget)
        
        # --- METRIC CARDS ---
        cards_layout = QGridLayout()
        cards_layout.setSpacing(15)
        
        # 1. Internet Status Card
        self.status_card = QFrame(self)
        self.status_card.setObjectName("dashboardCard")
        sc_layout = QVBoxLayout(self.status_card)
        sc_lbl = QLabel("INTERNET STATUS", self.status_card)
        sc_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #B0B0B0;")
        self.status_val = QLabel("🟢 Connected", self.status_card)
        self.status_val.setStyleSheet("font-size: 20px; font-weight: bold; color: #00C853; margin-top: 5px;")
        self.isp_val = QLabel("Detecting ISP...", self.status_card)
        self.isp_val.setStyleSheet("font-size: 12px; color: #888888;")
        sc_layout.addWidget(sc_lbl)
        sc_layout.addWidget(self.status_val)
        sc_layout.addWidget(self.isp_val)
        cards_layout.addWidget(self.status_card, 0, 0)
        
        # 2. Public IP / Gateway Card
        self.ip_card = QFrame(self)
        self.ip_card.setObjectName("dashboardCard")
        ipc_layout = QVBoxLayout(self.ip_card)
        ipc_lbl = QLabel("IP DETAILS", self.ip_card)
        ipc_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #B0B0B0;")
        self.public_ip_val = QLabel("Public: Loading...", self.ip_card)
        self.public_ip_val.setStyleSheet("font-size: 14px; font-weight: bold; margin-top: 5px;")
        self.gateway_val = QLabel("Gateway: Loading...", self.ip_card)
        self.gateway_val.setStyleSheet("font-size: 12px; color: #888888;")
        ipc_layout.addWidget(ipc_lbl)
        ipc_layout.addWidget(self.public_ip_val)
        ipc_layout.addWidget(self.gateway_val)
        cards_layout.addWidget(self.ip_card, 0, 1)
        
        # 3. Discovered Devices Card
        self.device_card = QFrame(self)
        self.device_card.setObjectName("dashboardCard")
        dc_layout = QVBoxLayout(self.device_card)
        dc_lbl = QLabel("DISCOVERED DEVICES", self.device_card)
        dc_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #B0B0B0;")
        self.device_val = QLabel("0 Total", self.device_card)
        self.device_val.setStyleSheet("font-size: 20px; font-weight: bold; color: #00B0FF; margin-top: 5px;")
        self.device_split_val = QLabel("0 Online | 0 Offline", self.device_card)
        self.device_split_val.setStyleSheet("font-size: 12px; color: #888888;")
        dc_layout.addWidget(dc_lbl)
        dc_layout.addWidget(self.device_val)
        dc_layout.addWidget(self.device_split_val)
        cards_layout.addWidget(self.device_card, 0, 2)
        
        # 4. Security Alerts Card
        self.alerts_card = QFrame(self)
        self.alerts_card.setObjectName("alertCard")
        ac_layout = QVBoxLayout(self.alerts_card)
        ac_lbl = QLabel("SECURITY ALERTS", self.alerts_card)
        ac_lbl.setStyleSheet("font-size: 11px; font-weight: bold; color: #FFC107;")
        self.alerts_val = QLabel("0 Warnings", self.alerts_card)
        self.alerts_val.setStyleSheet("font-size: 20px; font-weight: bold; color: #FFC107; margin-top: 5px;")
        self.alerts_desc = QLabel("Active threat alerts", self.alerts_card)
        self.alerts_desc.setStyleSheet("font-size: 12px; color: #888888;")
        ac_layout.addWidget(ac_lbl)
        ac_layout.addWidget(self.alerts_val)
        ac_layout.addWidget(self.alerts_desc)
        cards_layout.addWidget(self.alerts_card, 0, 3)
        
        layout.addLayout(cards_layout)
        
        # --- SECOND ROW: LIVE PLOTS & SYSTEM METRICS ---
        row2_layout = QHBoxLayout()
        row2_layout.setSpacing(15)
        
        # 2A. PyQtGraph Bandwidth Plot Card
        self.graph_card = QFrame(self)
        self.graph_card.setObjectName("dashboardCard")
        gc_layout = QVBoxLayout(self.graph_card)
        
        graph_title = QLabel("Live Subnet Bandwidth Monitor (KB/s)", self.graph_card)
        graph_title.setStyleSheet("font-size: 12px; font-weight: bold; color: #B0B0B0;")
        gc_layout.addWidget(graph_title)
        
        # Initialize PyQtGraph
        pg.setConfigOption('background', '#242424')
        pg.setConfigOption('foreground', '#B0B0B0')
        self.plot_widget = pg.PlotWidget(self.graph_card)
        self.plot_widget.setMenuEnabled(False)
        self.plot_widget.setMouseEnabled(x=False, y=False)
        self.plot_widget.showGrid(x=True, y=True, alpha=0.15)
        
        # Create curves
        self.dl_curve = self.plot_widget.plot(
            pen=pg.mkPen(color='#00B0FF', width=2), 
            name="Download"
        )
        self.ul_curve = self.plot_widget.plot(
            pen=pg.mkPen(color='#00C853', width=2), 
            name="Upload"
        )
        gc_layout.addWidget(self.plot_widget)
        
        row2_layout.addWidget(self.graph_card, 6)  # stretch 6
        
        # 2B. System Load Card
        self.sys_card = QFrame(self)
        self.sys_card.setObjectName("dashboardCard")
        sys_layout = QVBoxLayout(self.sys_card)
        
        sys_title = QLabel("System Resource Load", self.sys_card)
        sys_title.setStyleSheet("font-size: 12px; font-weight: bold; color: #B0B0B0;")
        sys_layout.addWidget(sys_title)
        
        # CPU Progress
        cpu_lbl = QLabel("CPU Load", self.sys_card)
        self.cpu_bar = QProgressBar(self.sys_card)
        self.cpu_bar.setValue(0)
        
        # Memory Progress
        mem_lbl = QLabel("Memory Load", self.sys_card)
        self.mem_bar = QProgressBar(self.sys_card)
        self.mem_bar.setValue(0)
        
        # Subnet diagnostic info
        self.diag_lbl = QLabel("Active Net Interface:\nWiFi-2\nDNS 1: 192.168.1.1\nDNS 2: 8.8.8.8", self.sys_card)
        self.diag_lbl.setStyleSheet("color: #888888; font-size: 12px; line-height: 1.6; margin-top: 15px;")
        
        sys_layout.addWidget(cpu_lbl)
        sys_layout.addWidget(self.cpu_bar)
        sys_layout.addWidget(Spacer(1, 10))
        sys_layout.addWidget(mem_lbl)
        sys_layout.addWidget(self.mem_bar)
        sys_layout.addWidget(self.diag_lbl)
        sys_layout.addStretch()
        
        row2_layout.addWidget(self.sys_card, 4)  # stretch 4
        
        layout.addLayout(row2_layout)
        
        # Initial updates
        self.update_gateway_info()
        self.update_devices_metrics()
        self.update_alerts_count()

    def update_gateway_info(self):
        import socket
        ip = self.scanner.local_ip
        sub = self.scanner.subnet
        if ip:
            # Assume gateway is .1 of subnet usually
            parts = ip.split(".")
            gateway = f"{parts[0]}.{parts[1]}.{parts[2]}.1"
            self.gateway_val.setText(f"Gateway: {gateway}")
            self.diag_lbl.setText(f"Interface: Standard Net\nSubnet Mask: {self.scanner.netmask}\nPrimary DNS: {gateway}\nSecondary DNS: 8.8.8.8")
        else:
            self.gateway_val.setText("Gateway: N/A")

    def update_devices_metrics(self):
        try:
            devices = self.db.get_devices()
            total = len(devices)
            online = sum(1 for d in devices if d["Status"] == "Online")
            offline = total - online
            
            self.device_val.setText(f"{total} Devices")
            self.device_split_val.setText(f"{online} Online | {offline} Offline")
        except Exception as e:
            logger.error(f"Error loading device statistics for dashboard: {e}")

    def update_alerts_count(self):
        try:
            alerts = self.db.get_alerts()
            count = len(alerts)
            self.alerts_val.setText(f"{count} Warning(s)")
            if count > 0:
                self.alerts_card.setStyleSheet("background-color: #242424; border: 1px solid #FFC107; border-radius: 8px;")
            else:
                self.alerts_card.setStyleSheet("background-color: #242424; border: 1px solid #3A3A3A; border-radius: 8px;")
        except Exception as e:
            logger.error(f"Error loading alerts count: {e}")

    @Slot(str, str, str)
    def on_public_ip_fetched(self, ip, isp, country):
        if ip == "Offline":
            self.status_val.setText("🔴 Disconnected")
            self.status_val.setStyleSheet("font-size: 20px; font-weight: bold; color: #F44336; margin-top: 5px;")
            self.public_ip_val.setText("Public IP: Unknown")
        else:
            self.status_val.setText("🟢 Connected")
            self.status_val.setStyleSheet("font-size: 20px; font-weight: bold; color: #00C853; margin-top: 5px;")
            self.public_ip_val.setText(f"Public: {ip}")
            
        self.isp_val.setText(f"{isp} ({country})")

    @Slot(float, float, float, float)
    def update_live_metrics(self, cpu, ram, dl_speed, ul_speed):
        # Update progress bars
        self.cpu_bar.setValue(int(cpu))
        self.mem_bar.setValue(int(ram))
        
        # Convert speeds to KB/s for the graph
        dl_kb = dl_speed / 1024.0
        ul_kb = ul_speed / 1024.0
        
        # Append to deques
        self.dl_data.append(dl_kb)
        self.ul_data.append(ul_kb)
        
        # Redraw plots
        self.dl_curve.setData(self.time_data, list(self.dl_data))
        self.ul_curve.setData(self.time_data, list(self.ul_data))

    def update_theme_colors(self, theme):
        bg_col = '#242424' if theme == "dark" else '#FFFFFF'
        fg_col = '#B0B0B0' if theme == "dark" else '#6C757D'
        grid_col = '#3A3A3A' if theme == "dark" else '#DEE2E6'
        
        # Re-stylize PlotWidget background and grid
        self.plot_widget.setBackground(bg_col)
        # Update styling colors
        styles = f"background-color: {bg_col}; border: 1px solid {grid_col}; border-radius: 8px;"
        
        # Make card labels style adjustments
        # We can update self.graph_card style
        self.graph_card.setStyleSheet(styles)
        self.sys_card.setStyleSheet(styles)
        self.status_card.setStyleSheet(styles)
        self.ip_card.setStyleSheet(styles)
        self.device_card.setStyleSheet(styles)

    def showEvent(self, event):
        # Refresh figures whenever page shows up
        self.update_devices_metrics()
        self.update_alerts_count()
        self.update_gateway_info()
        super().showEvent(event)

class Spacer(QWidget):
    def __init__(self, width=1, height=1, parent=None):
        super().__init__(parent)
        self.setFixedSize(width, height)
