from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, QListWidget,
    QLineEdit, QComboBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox
)
from PySide6.QtCore import Qt, Slot
from loguru import logger

class PresencePage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        
        self.setup_ui()
        self.load_people()
        self.load_presence_logs()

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
        
        self.title_lbl = QLabel("People & Presence Logs", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Track arrival and departure timeline events for linked family profile devices.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        header_layout.addWidget(title_widget)
        
        header_layout.addStretch()
        
        # Refresh Logs Button
        self.refresh_btn = QPushButton("🔄 Refresh Presence Timelines", self)
        self.refresh_btn.clicked.connect(self.refresh_view)
        header_layout.addWidget(self.refresh_btn)
        
        layout.addLayout(header_layout)
        
        # --- BODY SPLIT ---
        body_layout = QHBoxLayout()
        body_layout.setSpacing(15)
        
        # Left Master: People Profiles & Link Device form
        master_card = QFrame(self)
        master_card.setObjectName("cardFrame")
        mc_layout = QVBoxLayout(master_card)
        mc_layout.setContentsMargins(15, 15, 15, 15)
        mc_layout.setSpacing(10)
        
        mc_layout.addWidget(QLabel("<b>Family Profiles:</b>", master_card))
        
        self.people_list_widget = QListWidget(master_card)
        self.people_list_widget.currentRowChanged.connect(self.on_person_selected)
        mc_layout.addWidget(self.people_list_widget)
        
        # Add profile row
        add_profile_layout = QHBoxLayout()
        self.name_input = QLineEdit(master_card)
        self.name_input.setPlaceholderText("Profile Name")
        add_profile_layout.addWidget(self.name_input)
        
        self.add_profile_btn = QPushButton("➕ Add", master_card)
        self.add_profile_btn.clicked.connect(self.add_profile)
        add_profile_layout.addWidget(self.add_profile_btn)
        mc_layout.addLayout(add_profile_layout)
        
        # Link Device row
        mc_layout.addWidget(QLabel("<b>Assign Device:</b>", master_card))
        self.device_combo = QComboBox(master_card)
        mc_layout.addWidget(self.device_combo)
        
        self.link_btn = QPushButton("🔗 Assign Device to Profile", master_card)
        self.link_btn.setObjectName("primaryButton")
        self.link_btn.clicked.connect(self.link_device)
        mc_layout.addWidget(self.link_btn)
        
        # Delete Profile Button
        self.delete_profile_btn = QPushButton("🗑️ Remove Profile", master_card)
        self.delete_profile_btn.clicked.connect(self.delete_profile)
        mc_layout.addWidget(self.delete_profile_btn)
        
        body_layout.addWidget(master_card, 4) # stretch 4
        
        # Right Detail: Presence Log Timeline
        timeline_card = QFrame(self)
        timeline_card.setObjectName("cardFrame")
        tl_layout = QVBoxLayout(timeline_card)
        tl_layout.setContentsMargins(15, 15, 15, 15)
        tl_layout.setSpacing(10)
        
        tl_layout.addWidget(QLabel("<b>Timeline Events History:</b>", timeline_card))
        
        self.logs_table = QTableWidget(timeline_card)
        self.logs_table.setColumnCount(4)
        self.logs_table.setHorizontalHeaderLabels(["Timestamp", "Profile", "Device Info", "Event Type"])
        self.logs_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.logs_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.logs_table.verticalHeader().setVisible(False)
        tl_layout.addWidget(self.logs_table)
        
        body_layout.addWidget(timeline_card, 6) # stretch 6
        
        layout.addLayout(body_layout)

    def load_people(self):
        self.people_list_widget.clear()
        
        try:
            people = self.db.get_people()
            for p in people:
                # Add profile item storing data
                self.people_list_widget.addItem(p["Name"])
        except Exception as e:
            logger.error(f"Error loading profiles: {e}")
            
        # Also populate devices dropdown combo
        self.device_combo.clear()
        self.device_combo.addItem("-- Select Device to Assign --", None)
        try:
            devices = self.db.get_devices()
            for d in devices:
                label = f"{d.get('Hostname') or d.get('IP')} ({d['IP']})"
                self.device_combo.addItem(label, d["DeviceID"])
        except Exception as e:
            logger.error(f"Error loading assign devices: {e}")

    def load_presence_logs(self):
        try:
            logs = self.db.get_presence_logs(limit=100)
            self.logs_table.setRowCount(len(logs))
            
            for idx, log in enumerate(logs):
                # Format ISO timestamp
                time_str = log["Time"].replace("T", " ")[:19]
                self.logs_table.setItem(idx, 0, QTableWidgetItem(time_str))
                
                person_name = log.get("PersonName") or "Unassigned Device"
                self.logs_table.setItem(idx, 1, QTableWidgetItem(person_name))
                
                device_info = f"{log.get('Hostname') or log.get('IP')} ({log.get('IP')})"
                self.logs_table.setItem(idx, 2, QTableWidgetItem(device_info))
                
                # Style arrival/departure tag
                event = log["Event"]
                event_item = QTableWidgetItem(event)
                if event == "Arrived":
                    event_item.setForeground(Qt.green)
                else:
                    event_item.setForeground(Qt.red)
                self.logs_table.setItem(idx, 3, event_item)
        except Exception as e:
            logger.error(f"Error loading presence logs: {e}")

    @Slot()
    def refresh_view(self):
        self.load_people()
        self.load_presence_logs()

    @Slot()
    def add_profile(self):
        name = self.name_input.text().strip()
        if not name:
            return
            
        try:
            res = self.db.add_person(name)
            if res:
                self.name_input.clear()
                self.load_people()
            else:
                QMessageBox.warning(self, "Profile Exists", f"A profile with the name {name} already exists.")
        except Exception as e:
            logger.error(f"Error adding profile: {e}")

    @Slot()
    def delete_profile(self):
        row = self.people_list_widget.currentRow()
        if row < 0:
            return
            
        try:
            people = self.db.get_people()
            person_id = people[row]["PersonID"]
            
            self.db.delete_person(person_id)
            self.load_people()
        except Exception as e:
            logger.error(f"Error removing profile: {e}")

    @Slot()
    def link_device(self):
        row = self.people_list_widget.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Selection Required", "Please select a family profile from the list first.")
            return
            
        device_id = self.device_combo.currentData()
        if not device_id:
            return
            
        try:
            people = self.db.get_people()
            person_id = people[row]["PersonID"]
            
            self.db.link_device_to_person(person_id, device_id)
            QMessageBox.information(self, "Device Linked", "The device was successfully assigned to this profile.")
            self.load_people()
            self.load_presence_logs()
        except Exception as e:
            logger.error(f"Error linking device: {e}")

    @Slot(int)
    def on_person_selected(self, index):
        if index < 0:
            return
        # Dynamic selection updates can be done here if needed
        pass

    def showEvent(self, event):
        self.refresh_view()
        super().showEvent(event)
