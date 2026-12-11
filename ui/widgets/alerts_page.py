from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt, Slot
from loguru import logger

class AlertsPage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        
        self.setup_ui()
        self.load_alerts()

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
        
        self.title_lbl = QLabel("System Alerts", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Audit security alerts and connection logs triggered by background discovery engines.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        header_layout.addWidget(title_widget)
        
        header_layout.addStretch()
        
        # Resolve All Button
        self.resolve_all_btn = QPushButton("✔️ Resolve All Alerts", self)
        self.resolve_all_btn.clicked.connect(self.resolve_all_alerts)
        header_layout.addWidget(self.resolve_all_btn)
        
        layout.addLayout(header_layout)
        
        # --- ALERTS TABLE ---
        self.alerts_table = QTableWidget(self)
        self.alerts_table.setColumnCount(6)
        self.alerts_table.setHorizontalHeaderLabels([
            "Timestamp", "Device ID / IP", "Alert Type", "Description", "Status", "Action"
        ])
        self.alerts_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.alerts_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.alerts_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.alerts_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.alerts_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.alerts_table.verticalHeader().setVisible(False)
        self.alerts_table.setSelectionBehavior(QTableWidget.SelectRows)
        
        layout.addWidget(self.alerts_table)

    def load_alerts(self):
        try:
            # Load active alerts
            alerts = self.db.get_alerts(limit=50, show_resolved=False)
            self.alerts_table.setRowCount(len(alerts))
            
            for row_idx, a in enumerate(alerts):
                alert_id = a["AlertID"]
                
                # Timestamp
                date_str = a["DateTime"].replace("T", " ")[:19]
                self.alerts_table.setItem(row_idx, 0, QTableWidgetItem(date_str))
                
                # Device ID / IP
                self.alerts_table.setItem(row_idx, 1, QTableWidgetItem(a["DeviceID"]))
                
                # Type (Color coding)
                type_item = QTableWidgetItem(a["AlertType"])
                if a["AlertType"] == "Security Warning":
                    type_item.setForeground(Qt.yellow)
                elif a["AlertType"] == "Device Offline":
                    type_item.setForeground(Qt.red)
                else:
                    type_item.setForeground(Qt.green)
                self.alerts_table.setItem(row_idx, 2, type_item)
                
                # Description
                self.alerts_table.setItem(row_idx, 3, QTableWidgetItem(a["Description"]))
                
                # Status
                self.alerts_table.setItem(row_idx, 4, QTableWidgetItem("Active"))
                
                # Resolve Button
                res_btn = QPushButton("Resolve", self.alerts_table)
                res_btn.setObjectName("primaryButton")
                res_btn.setFixedHeight(24)
                # Save alert_id to button object using custom attribute
                res_btn.setProperty("alert_id", alert_id)
                res_btn.clicked.connect(self.on_resolve_clicked)
                
                self.alerts_table.setCellWidget(row_idx, 5, res_btn)
                
        except Exception as e:
            logger.error(f"Error loading alerts table: {e}")

    @Slot()
    def on_resolve_clicked(self):
        btn = self.sender()
        if btn:
            alert_id = btn.property("alert_id")
            try:
                self.db.resolve_alert(alert_id)
                self.load_alerts()
                # Update dashboard alerts count
                self.main_win.dashboard_page.update_alerts_count()
            except Exception as e:
                logger.error(f"Error resolving alert {alert_id}: {e}")

    @Slot()
    def resolve_all_alerts(self):
        try:
            alerts = self.db.get_alerts(limit=100, show_resolved=False)
            for a in alerts:
                self.db.resolve_alert(a["AlertID"])
            self.load_alerts()
            # Update dashboard alert count
            self.main_win.dashboard_page.update_alerts_count()
            logger.info("All active alerts resolved.")
        except Exception as e:
            logger.error(f"Error resolving all alerts: {e}")

    def showEvent(self, event):
        self.load_alerts()
        super().showEvent(event)
