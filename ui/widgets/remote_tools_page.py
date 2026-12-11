import sys
import subprocess
import socket
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QComboBox, QLineEdit, QTextEdit
)
from PySide6.QtCore import Qt, Slot, QThread, Signal
from loguru import logger

class DiagnosticPingWorker(QThread):
    output_received = Signal(str)

    def __init__(self, ip):
        super().__init__()
        self.ip = ip

    def run(self):
        if sys.platform.startswith("win"):
            cmd = ["ping", "-n", "4", self.ip]
        else:
            cmd = ["ping", "-c", "4", self.ip]
            
        try:
            startupinfo = None
            if sys.platform.startswith("win"):
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = 0
                
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, startupinfo=startupinfo)
            while True:
                line = p.stdout.readline()
                if not line:
                    break
                self.output_received.emit(line.decode("utf-8", errors="ignore"))
            p.wait()
        except Exception as e:
            self.output_received.emit(f"Error running ping utility: {e}\n")

class RemoteToolsPage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        self.ping_worker = None
        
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
        
        self.title_lbl = QLabel("Remote Tools", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Execute administrator utilities, wake devices up, or initialize remote control shortcuts.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        layout.addWidget(title_widget)
        
        # --- SPLIT LAYOUT ---
        body_layout = QHBoxLayout()
        body_layout.setSpacing(15)
        
        # Left: Controls
        ctrl_card = QFrame(self)
        ctrl_card.setObjectName("cardFrame")
        cc_layout = QVBoxLayout(ctrl_card)
        cc_layout.setContentsMargins(15, 15, 15, 15)
        cc_layout.setSpacing(15)
        
        cc_layout.addWidget(QLabel("Select Target Device:", ctrl_card))
        self.target_combo = QComboBox(ctrl_card)
        self.target_combo.currentIndexChanged.connect(self.on_target_changed)
        cc_layout.addWidget(self.target_combo)
        
        # IP / MAC Manual Fields
        cc_layout.addWidget(QLabel("IP Address (Manual Override):", ctrl_card))
        self.ip_input = QLineEdit(ctrl_card)
        cc_layout.addWidget(self.ip_input)
        
        cc_layout.addWidget(QLabel("MAC Address (Manual Override):", ctrl_card))
        self.mac_input = QLineEdit(ctrl_card)
        cc_layout.addWidget(self.mac_input)
        
        # Remote Launchers Block
        cc_layout.addWidget(QLabel("Remote Launch Commands:", ctrl_card))
        
        row_ssh_rdp = QHBoxLayout()
        self.ssh_btn = QPushButton("🐚 Connect SSH", ctrl_card)
        self.ssh_btn.clicked.connect(self.run_ssh)
        self.rdp_btn = QPushButton("📺 Connect RDP", ctrl_card)
        self.rdp_btn.clicked.connect(self.run_rdp)
        row_ssh_rdp.addWidget(self.ssh_btn)
        row_ssh_rdp.addWidget(self.rdp_btn)
        cc_layout.addLayout(row_ssh_rdp)
        
        self.wol_btn = QPushButton("🔌 Broadcast Wake-on-LAN (WOL)", ctrl_card)
        self.wol_btn.setObjectName("primaryButton")
        self.wol_btn.clicked.connect(self.run_wol)
        cc_layout.addWidget(self.wol_btn)
        
        cc_layout.addStretch()
        body_layout.addWidget(ctrl_card, 4) # stretch 4
        
        # Right: Live diagnostics terminal
        diag_card = QFrame(self)
        diag_card.setObjectName("cardFrame")
        dc_layout = QVBoxLayout(diag_card)
        dc_layout.setContentsMargins(15, 15, 15, 15)
        
        diag_title_row = QHBoxLayout()
        diag_title_row.addWidget(QLabel("Network Diagnostics Terminal", diag_card))
        diag_title_row.addStretch()
        
        self.ping_btn = QPushButton("📡 Run ICMP Ping", diag_card)
        self.ping_btn.clicked.connect(self.run_ping_diagnostic)
        diag_title_row.addWidget(self.ping_btn)
        dc_layout.addLayout(diag_title_row)
        
        self.terminal = QTextEdit(diag_card)
        self.terminal.setReadOnly(True)
        self.terminal.setStyleSheet("font-family: Consolas, monospace; background-color: #1A1A1A; color: #00FF00; border-radius: 4px; padding: 10px;")
        dc_layout.addWidget(self.terminal)
        
        body_layout.addWidget(diag_card, 6) # stretch 6
        
        layout.addLayout(body_layout)

    def load_target_dropdown(self):
        self.target_combo.clear()
        try:
            devices = self.db.get_devices()
            devices.sort(key=lambda x: x["Status"] == "Offline")
            for d in devices:
                host = d["Hostname"] or "Unknown"
                display = f"🟢 {d['IP']} ({host})" if d["Status"] == "Online" else f"🔴 {d['IP']} ({host})"
                self.target_combo.addItem(display, d)
        except Exception as e:
            logger.error(f"Error loading remote tools target combobox: {e}")

    def on_target_changed(self, index):
        if index < 0:
            return
        device = self.target_combo.itemData(index)
        if device:
            self.ip_input.setText(device.get("IP", ""))
            self.mac_input.setText(device.get("MAC", ""))

    @Slot()
    def run_wol(self):
        mac = self.mac_input.text().strip()
        if not mac:
            self.terminal.append("Error: No MAC address available for WOL magic broadcast.\n")
            return
            
        try:
            cleaned = mac.replace(":", "").replace("-", "")
            if len(cleaned) != 12:
                self.terminal.append(f"Error: Invalid MAC format '{mac}'\n")
                return
                
            data = bytes.fromhex('FF' * 6 + cleaned * 16)
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(data, ('255.255.255.255', 9))
            sock.close()
            
            self.terminal.append(f"Wake-on-LAN: Broadcast Magic Packet sent to MAC {mac}.\n")
            logger.info(f"WOL Magic Packet sent from Remote Tools page to {mac}")
        except Exception as e:
            self.terminal.append(f"Error sending WOL: {e}\n")

    @Slot()
    def run_ssh(self):
        ip = self.ip_input.text().strip()
        if not ip:
            return
        self.terminal.append(f"SSH: Initializing connection shortcut to {ip}...\n")
        try:
            subprocess.Popen(["cmd.exe", "/c", "start", "ssh", f"admin@{ip}"])
        except Exception as e:
            self.terminal.append(f"Error: Could not open command shell: {e}\n")

    @Slot()
    def run_rdp(self):
        ip = self.ip_input.text().strip()
        if not ip:
            return
        self.terminal.append(f"RDP: Spawning Windows Remote Desktop client targeting {ip}...\n")
        try:
            subprocess.Popen(["mstsc.exe", f"/v:{ip}"])
        except Exception as e:
            self.terminal.append(f"Error: Could not spawn mstsc: {e}\n")

    @Slot()
    def run_ping_diagnostic(self):
        ip = self.ip_input.text().strip()
        if not ip:
            self.terminal.append("Error: Please select or type an IP address to ping.\n")
            return
            
        self.terminal.clear()
        self.terminal.append(f"Pinging {ip} with 4 packets...\n")
        self.ping_btn.setEnabled(False)
        
        self.ping_worker = DiagnosticPingWorker(ip)
        self.ping_worker.output_received.connect(self.on_ping_output)
        self.ping_worker.finished.connect(self.on_ping_finished)
        self.ping_worker.start()

    @Slot(str)
    def on_ping_output(self, text):
        self.terminal.append(text)

    @Slot()
    def on_ping_finished(self):
        self.ping_btn.setEnabled(True)
        self.terminal.append("\nPing test completed.\n")

    def showEvent(self, event):
        self.load_target_dropdown()
        super().showEvent(event)
