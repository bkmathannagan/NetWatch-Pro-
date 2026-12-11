import sys
import subprocess
import re
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt, QThread, Signal, Slot
from loguru import logger
import pyqtgraph as pg

class WiFiScanWorker(QThread):
    scan_completed = Signal(list)

    def run(self):
        networks = []
        if not sys.platform.startswith("win"):
            # Mock Wi-Fi list on Linux/macOS for compatibility
            networks = self.get_mock_wifi_networks()
            self.scan_completed.emit(networks)
            return

        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            
            # Executing Windows command to list nearby SSIDs and BSSIDs
            stdout = subprocess.check_output(
                ["netsh", "wlan", "show", "networks", "mode=bssid"],
                startupinfo=startupinfo
            ).decode("utf-8", errors="ignore")
            
            networks = self.parse_netsh_output(stdout)
        except Exception as e:
            logger.error(f"Error executing netsh wlan scanner: {e}")
            networks = self.get_mock_wifi_networks()

        self.scan_completed.emit(networks)

    def parse_netsh_output(self, stdout):
        networks = []
        current_net = {}
        current_bssid = {}
        
        for line in stdout.split("\n"):
            line = line.strip()
            if not line:
                continue
                
            if line.startswith("SSID "):
                if current_net:
                    if current_bssid:
                        current_net["BSSIDs"].append(current_bssid)
                        current_bssid = {}
                    networks.append(current_net)
                ssid_name = line.split(":", 1)[1].strip()
                if not ssid_name:
                    ssid_name = "[Hidden SSID]"
                current_net = {"SSID": ssid_name, "BSSIDs": [], "Auth": "Unknown", "Encrypt": "Unknown"}
            elif line.startswith("Authentication"):
                if current_net:
                    current_net["Auth"] = line.split(":", 1)[1].strip()
            elif line.startswith("Encryption"):
                if current_net:
                    current_net["Encrypt"] = line.split(":", 1)[1].strip()
            elif line.startswith("BSSID "):
                if current_bssid:
                    current_net["BSSIDs"].append(current_bssid)
                mac_val = line.split(":", 1)[1].strip().upper()
                current_bssid = {"MAC": mac_val, "Signal": "0%", "Channel": "0", "Radio": "Unknown"}
            elif line.startswith("Signal"):
                if current_bssid:
                    current_bssid["Signal"] = line.split(":", 1)[1].strip()
            elif line.startswith("Channel"):
                if current_bssid:
                    current_bssid["Channel"] = line.split(":", 1)[1].strip()
            elif line.startswith("Radio type"):
                if current_bssid:
                    current_bssid["Radio"] = line.split(":", 1)[1].strip()
                    
        # Add remaining entries
        if current_net:
            if current_bssid:
                current_net["BSSIDs"].append(current_bssid)
            networks.append(current_net)
            
        return networks

    def get_mock_wifi_networks(self):
        # Fallback Mock data for dev mode
        return [
            {
                "SSID": "Staff-WiFi_5G",
                "Auth": "WPA2-Enterprise",
                "Encrypt": "AES",
                "BSSIDs": [
                    {"MAC": "00:11:22:AA:BB:CC", "Signal": "92%", "Channel": "36", "Radio": "802.11ac"},
                    {"MAC": "00:11:22:AA:BB:DD", "Signal": "65%", "Channel": "40", "Radio": "802.11ac"}
                ]
            },
            {
                "SSID": "NetWatch-IoT",
                "Auth": "WPA2-Personal",
                "Encrypt": "AES",
                "BSSIDs": [
                    {"MAC": "E0:3F:49:12:34:56", "Signal": "84%", "Channel": "6", "Radio": "802.11n"}
                ]
            },
            {
                "SSID": "Nearby-Linksys",
                "Auth": "WPA2-Personal",
                "Encrypt": "AES",
                "BSSIDs": [
                    {"MAC": "3C:46:D8:99:88:77", "Signal": "42%", "Channel": "11", "Radio": "802.11n"}
                ]
            },
            {
                "SSID": "Guest-Network",
                "Auth": "Open",
                "Encrypt": "None",
                "BSSIDs": [
                    {"MAC": "B8:27:EB:AA:55:66", "Signal": "58%", "Channel": "1", "Radio": "802.11g"}
                ]
            }
        ]

class WiFiAnalyzerPage(QWidget):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_win = main_window
        self.worker = None
        
        self.setup_ui()
        self.trigger_scan()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BLOCK ---
        header_layout = QHBoxLayout()
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("WiFi Analyzer", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Analyze nearby Wi-Fi network signals, radio channels, and connection congestion.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        header_layout.addWidget(title_widget)
        
        header_layout.addStretch()
        
        # Scan Button
        self.scan_btn = QPushButton("📶 Scan Nearby Networks", self)
        self.scan_btn.setObjectName("primaryButton")
        self.scan_btn.clicked.connect(self.trigger_scan)
        header_layout.addWidget(self.scan_btn)
        
        layout.addLayout(header_layout)
        
        # --- BEST CHANNELS WIDGETS ---
        recom_card = QFrame(self)
        recom_card.setObjectName("cardFrame")
        rc_layout = QHBoxLayout(recom_card)
        rc_layout.setContentsMargins(15, 15, 15, 15)
        
        self.best_24_lbl = QLabel("<b>Best 2.4 GHz Channel:</b> Calculating...", recom_card)
        self.best_24_lbl.setStyleSheet("font-size: 13px; color: #00C853;")
        
        self.best_5_lbl = QLabel("<b>Best 5 GHz Channel:</b> Calculating...", recom_card)
        self.best_5_lbl.setStyleSheet("font-size: 13px; color: #00B0FF;")
        
        rc_layout.addWidget(self.best_24_lbl)
        rc_layout.addStretch()
        rc_layout.addWidget(self.best_5_lbl)
        
        layout.addWidget(recom_card)
        
        # --- PLOT & GRID SPLIT ---
        body_layout = QHBoxLayout()
        body_layout.setSpacing(15)
        
        # Left: channels distribution bar graph
        graph_card = QFrame(self)
        graph_card.setObjectName("cardFrame")
        gc_layout = QVBoxLayout(graph_card)
        
        graph_lbl = QLabel("Channel Congestion Map (2.4 GHz)", graph_card)
        graph_lbl.setStyleSheet("font-weight: bold; color: #B0B0B0;")
        gc_layout.addWidget(graph_lbl)
        
        # Initialize PyQtGraph BarChart
        self.plot_widget = pg.PlotWidget(graph_card)
        self.plot_widget.setMenuEnabled(False)
        self.plot_widget.setMouseEnabled(x=False, y=False)
        self.plot_widget.showGrid(x=True, y=True, alpha=0.15)
        self.plot_widget.setBackground("#242424")
        gc_layout.addWidget(self.plot_widget)
        
        body_layout.addWidget(graph_card, 4) # stretch 4
        
        # Right: Wifi Table list
        table_card = QFrame(self)
        table_card.setObjectName("cardFrame")
        tc_layout = QVBoxLayout(table_card)
        
        table_lbl = QLabel("Nearby Access Points", table_card)
        table_lbl.setStyleSheet("font-weight: bold; color: #B0B0B0;")
        tc_layout.addWidget(table_lbl)
        
        self.wifi_table = QTableWidget(table_card)
        self.wifi_table.setColumnCount(7)
        self.wifi_table.setHorizontalHeaderLabels([
            "SSID", "BSSID MAC", "Signal", "Channel", "Radio Band", "Auth", "Encrypt"
        ])
        self.wifi_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.wifi_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.wifi_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.wifi_table.verticalHeader().setVisible(False)
        tc_layout.addWidget(self.wifi_table)
        
        body_layout.addWidget(table_card, 6) # stretch 6
        
        layout.addLayout(body_layout)

    @Slot()
    def trigger_scan(self):
        self.scan_btn.setEnabled(False)
        self.scan_btn.setText("Scanning Wi-Fi...")
        
        self.worker = WiFiScanWorker(self)
        self.worker.scan_completed.connect(self.on_scan_completed)
        self.worker.start()

    @Slot(list)
    def on_scan_completed(self, networks):
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText("📶 Scan Nearby Networks")
        
        # Populate Table
        flat_list = []
        for net in networks:
            for bssid in net["BSSIDs"]:
                flat_list.append({
                    "SSID": net["SSID"],
                    "Auth": net["Auth"],
                    "Encrypt": net["Encrypt"],
                    "MAC": bssid["MAC"],
                    "Signal": bssid["Signal"],
                    "Channel": bssid["Channel"],
                    "Radio": bssid["Radio"]
                })
                
        # Sort by signal strength
        def get_signal_val(x):
            try:
                return int(x["Signal"].replace("%", ""))
            except Exception:
                return 0
        flat_list.sort(key=get_signal_val, reverse=True)
        
        self.wifi_table.setRowCount(len(flat_list))
        for row_idx, item in enumerate(flat_list):
            self.wifi_table.setItem(row_idx, 0, QTableWidgetItem(item["SSID"]))
            self.wifi_table.setItem(row_idx, 1, QTableWidgetItem(item["MAC"]))
            self.wifi_table.setItem(row_idx, 2, QTableWidgetItem(item["Signal"]))
            self.wifi_table.setItem(row_idx, 3, QTableWidgetItem(item["Channel"]))
            self.wifi_table.setItem(row_idx, 4, QTableWidgetItem(item["Radio"]))
            self.wifi_table.setItem(row_idx, 5, QTableWidgetItem(item["Auth"]))
            self.wifi_table.setItem(row_idx, 6, QTableWidgetItem(item["Encrypt"]))
            
        # Analyze congestion & update recommendations
        self.analyze_congestion(flat_list)

    def analyze_congestion(self, ap_list):
        # 1. Congestion for 2.4 GHz channels (1 to 13)
        # We calculate the sum of signals occupying each channel
        channels_load = {ch: 0.0 for ch in range(1, 14)}
        
        # 5GHz channels tracking
        channels_5g = {36: 0, 40: 0, 44: 0, 48: 0, 149: 0, 153: 0, 157: 0, 161: 0}
        
        for ap in ap_list:
            try:
                ch = int(ap["Channel"])
                sig = int(ap["Signal"].replace("%", ""))
                
                if ch in channels_load:
                    channels_load[ch] += sig
                elif ch in channels_5g:
                    channels_5g[ch] += sig
            except Exception:
                pass
                
        # Recommended 2.4 GHz: typically we look at channels 1, 6, 11 (non-overlapping)
        ch_recom_list = [1, 6, 11]
        best_24 = min(ch_recom_list, key=lambda c: channels_load[c])
        self.best_24_lbl.setText(f"<b>Best 2.4 GHz Channel:</b> Channel {best_24} (Lowest load: {channels_load[best_24]:.0f})")
        
        # Recommended 5 GHz
        best_5 = min(channels_5g.keys(), key=lambda c: channels_5g[c])
        self.best_5_lbl.setText(f"<b>Best 5 GHz Channel:</b> Channel {best_5} (Lowest load: {channels_5g[best_5]:.0f})")
        
        # 2. Draw Bar graph of 2.4 GHz channel occupancy
        self.plot_widget.clear()
        
        x = list(channels_load.keys())
        y = list(channels_load.values())
        
        # Draw BarChart
        bargraph = pg.BarGraphItem(x=x, height=y, width=0.6, brush='#00C853')
        self.plot_widget.addItem(bargraph)
        self.plot_widget.setLabel('left', 'Total Signal Index')
        self.plot_widget.setLabel('bottom', '2.4 GHz Channels')
        
    def showEvent(self, event):
        self.trigger_scan()
        super().showEvent(event)
