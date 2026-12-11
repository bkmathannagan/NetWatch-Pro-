import socket
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTextEdit
from PySide6.QtCore import Qt, QThread, Signal, Slot
from modules.plugins.base import BasePlugin

class PortAuditWorker(QThread):
    log_msg = Signal(str)
    completed = Signal()

    def __init__(self, devices, port, timeout=0.5):
        super().__init__()
        self.devices = devices
        self.port = port
        self.timeout = timeout

    def run(self):
        self.log_msg.emit(f"Starting audit sweep for TCP Port {self.port} on {len(self.devices)} hosts...\n")
        
        open_hosts = []
        for d in self.devices:
            ip = d.get("IP")
            hostname = d.get("Hostname") or "Unknown"
            if not ip:
                continue
                
            self.log_msg.emit(f"Checking {ip} ({hostname})...")
            
            # Simple socket connect check
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(self.timeout)
            try:
                res = sock.connect_ex((ip, self.port))
                if res == 0:
                    self.log_msg.emit(f"➡️ [OPEN] Port {self.port} is OPEN on {ip} ({hostname})\n")
                    open_hosts.append(d)
                else:
                    self.log_msg.emit(" Closed.\n")
            except Exception as e:
                self.log_msg.emit(f" Error: {e}\n")
            finally:
                sock.close()
                
        self.log_msg.emit("-------------------------------------------\n")
        self.log_msg.emit(f"Audit Complete. Found {len(open_hosts)} host(s) exposing Port {self.port}.\n")
        self.completed.emit()

class PortCheckerWidget(QWidget):
    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self.db = db_manager
        self.worker = None
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)
        
        # Header description
        desc_lbl = QLabel(
            "<b>Local Port Auditor</b><br>"
            "This plugin performs a quick TCP connection audit targeting a specific port "
            "across all discovered network devices in your database.", self
        )
        desc_lbl.setStyleSheet("line-height: 1.4;")
        layout.addWidget(desc_lbl)
        
        # Config row
        row = QHBoxLayout()
        row.addWidget(QLabel("Target TCP Port:", self))
        
        self.port_input = QLineEdit(self)
        self.port_input.setPlaceholderText("e.g. 80")
        self.port_input.setText("80")
        self.port_input.setFixedWidth(100)
        row.addWidget(self.port_input)
        
        self.scan_btn = QPushButton("🔍 Audit Subnet Devices", self)
        self.scan_btn.setObjectName("primaryButton")
        self.scan_btn.clicked.connect(self.start_audit)
        row.addWidget(self.scan_btn)
        row.addStretch()
        
        layout.addLayout(row)
        
        # Console output
        self.console = QTextEdit(self)
        self.console.setReadOnly(True)
        self.console.setStyleSheet(
            "font-family: Consolas, monospace; "
            "background-color: #1A1A1A; "
            "color: #00FF00; "
            "border-radius: 4px; "
            "padding: 10px;"
        )
        layout.addWidget(self.console)

    def start_audit(self):
        try:
            port = int(self.port_input.text().strip())
        except ValueError:
            self.console.append("Error: Please specify a valid port integer (1-65535).\n")
            return
            
        devices = self.db.get_devices(filter_status="Online")
        if not devices:
            self.console.append("Error: No online devices found in database. Run discovery sweep first.\n")
            return
            
        self.scan_btn.setEnabled(False)
        self.console.clear()
        
        # Spawn background audit worker QThread
        self.worker = PortAuditWorker(devices, port)
        self.worker.log_msg.connect(self.on_log_msg)
        self.worker.completed.connect(self.on_audit_completed)
        self.worker.start()

    @Slot(str)
    def on_log_msg(self, text):
        self.console.insertPlainText(text)
        # Scroll console to bottom
        self.console.verticalScrollBar().setValue(self.console.verticalScrollBar().maximum())

    @Slot()
    def on_audit_completed(self):
        self.scan_btn.setEnabled(True)

class PortCheckerPlugin(BasePlugin):
    def get_name(self) -> str:
        return "🔍 Local Port Auditor"

    def get_description(self) -> str:
        return "Audits a custom TCP port across all online hosts in the database."

    def get_widget(self, parent=None) -> QWidget:
        # Create and return our custom interactive widget
        return PortCheckerWidget(self.db, parent)
