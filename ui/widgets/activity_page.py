from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget, QTableWidgetItem, QHeaderView
)
from PySide6.QtCore import Qt, Slot
import pyqtgraph as pg
from loguru import logger
from services.activity_monitor import ActivityMonitorWorker

class ActivityPage(QWidget):
    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_win = main_window
        self.activities = {}
        
        self.setup_ui()
        self.start_monitor()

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
        
        self.title_lbl = QLabel("Activity & Application Monitor", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Real-time network traffic categorization and socket connections count of the host computer.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        header_layout.addWidget(title_widget)
        layout.addLayout(header_layout)
        
        # --- GENERAL SYSTEM SUMMARY ---
        summary_layout = QHBoxLayout()
        summary_layout.setSpacing(15)
        
        # DL Speed Card
        self.dl_card = QFrame(self)
        self.dl_card.setObjectName("cardFrame")
        dl_lay = QVBoxLayout(self.dl_card)
        self.dl_lbl = QLabel("DOWNLOAD SPEED", self.dl_card)
        self.dl_lbl.setStyleSheet("font-size: 11px; color: #888888; font-weight: bold;")
        self.dl_val = QLabel("0.0 KB/s", self.dl_card)
        self.dl_val.setStyleSheet("font-size: 24px; font-weight: bold; color: #00C853;")
        dl_lay.addWidget(self.dl_lbl)
        dl_lay.addWidget(self.dl_val)
        summary_layout.addWidget(self.dl_card, 1)
        
        # UL Speed Card
        self.ul_card = QFrame(self)
        self.ul_card.setObjectName("cardFrame")
        ul_lay = QVBoxLayout(self.ul_card)
        self.ul_lbl = QLabel("UPLOAD SPEED", self.ul_card)
        self.ul_lbl.setStyleSheet("font-size: 11px; color: #888888; font-weight: bold;")
        self.ul_val = QLabel("0.0 KB/s", self.ul_card)
        self.ul_val.setStyleSheet("font-size: 24px; font-weight: bold; color: #00B0FF;")
        ul_lay.addWidget(self.ul_lbl)
        ul_lay.addWidget(self.ul_val)
        summary_layout.addWidget(self.ul_card, 1)
        
        # Active Connections Card
        self.conn_card = QFrame(self)
        self.conn_card.setObjectName("cardFrame")
        conn_lay = QVBoxLayout(self.conn_card)
        self.conn_lbl = QLabel("ACTIVE CONNECTIONS", self.conn_card)
        self.conn_lbl.setStyleSheet("font-size: 11px; color: #888888; font-weight: bold;")
        self.conn_val = QLabel("0", self.conn_card)
        self.conn_val.setStyleSheet("font-size: 24px; font-weight: bold; color: #FFC107;")
        conn_lay.addWidget(self.conn_lbl)
        conn_lay.addWidget(self.conn_val)
        summary_layout.addWidget(self.conn_card, 1)
        
        layout.addLayout(summary_layout)
        
        # --- PROCESSES TABLE GRID ---
        table_card = QFrame(self)
        table_card.setObjectName("cardFrame")
        tc_layout = QVBoxLayout(table_card)
        tc_layout.setContentsMargins(15, 15, 15, 15)
        
        tc_layout.addWidget(QLabel("<b>Active Network-Using Processes:</b>", table_card))
        
        self.activity_table = QTableWidget(table_card)
        self.activity_table.setColumnCount(7)
        self.activity_table.setHorizontalHeaderLabels([
            "Application Process", "Category / Signature", "Downloads", "Uploads", "Sockets", "Protocols", "Matched Destinations"
        ])
        self.activity_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.activity_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.activity_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.activity_table.verticalHeader().setVisible(False)
        
        tc_layout.addWidget(self.activity_table)
        layout.addWidget(table_card, 2)

    def start_monitor(self):
        self.monitor_worker = ActivityMonitorWorker(interval_ms=1000)
        self.monitor_worker.activity_updated.connect(self.on_activity_updated)
        self.monitor_worker.start()

    @Slot(dict)
    def on_activity_updated(self, activities):
        self.activities = activities
        
        # Update summary counters
        total_dl = sum(act["DownloadRate"] for act in activities.values())
        total_ul = sum(act["UploadRate"] for act in activities.values())
        total_conns = sum(act["Connections"] for act in activities.values())
        
        # Format speeds
        if total_dl >= 1024.0:
            self.dl_val.setText(f"{total_dl/1024.0:.1f} MB/s")
        else:
            self.dl_val.setText(f"{total_dl:.1f} KB/s")
            
        if total_ul >= 1024.0:
            self.ul_val.setText(f"{total_ul/1024.0:.1f} MB/s")
        else:
            self.ul_val.setText(f"{total_ul:.1f} KB/s")
            
        self.conn_val.setText(str(total_conns))
        
        # Update Table rows
        self.activity_table.setRowCount(len(activities))
        
        for idx, (pid, act) in enumerate(activities.items()):
            # Process & PID
            self.activity_table.setItem(idx, 0, QTableWidgetItem(f"{act['Process']} (PID: {pid})"))
            
            # Category signature
            self.activity_table.setItem(idx, 1, QTableWidgetItem(act["Category"]))
            
            # Rates
            dl = act["DownloadRate"]
            dl_str = f"{dl/1024.0:.1f} MB/s" if dl >= 1024.0 else f"{dl:.1f} KB/s"
            dl_item = QTableWidgetItem(dl_str)
            if dl > 1.0:
                dl_item.setForeground(Qt.green)
            self.activity_table.setItem(idx, 2, dl_item)
            
            ul = act["UploadRate"]
            ul_str = f"{ul/1024.0:.1f} MB/s" if ul >= 1024.0 else f"{ul:.1f} KB/s"
            ul_item = QTableWidgetItem(ul_str)
            if ul > 1.0:
                ul_item.setForeground(Qt.cyan)
            self.activity_table.setItem(idx, 3, ul_item)
            
            # Sockets
            self.activity_table.setItem(idx, 4, QTableWidgetItem(str(act["Connections"])))
            
            # Protocols
            self.activity_table.setItem(idx, 5, QTableWidgetItem(act["Protocols"]))
            
            # Destinations
            self.activity_table.setItem(idx, 6, QTableWidgetItem(act["Destination"]))

    def closeEvent(self, event):
        self.monitor_worker.stop()
        self.monitor_worker.wait()
        super().closeEvent(event)
