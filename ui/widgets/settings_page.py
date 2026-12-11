from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QLineEdit, QComboBox, QCheckBox, QFormLayout
)
from PySide6.QtCore import Qt, Slot
from loguru import logger
from modules.updates.updater import UpdateCheckerWorker

class SettingsPage(QWidget):
    def __init__(self, db_manager, alert_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.alert_mgr = alert_manager
        self.main_win = main_window
        # We access config from app or main window
        # In app.py we will attach config to main_win
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BLOCK ---
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("Configuration Settings", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Configure scan ranges, background intervals, notification alerts, and theme preferences.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        layout.addWidget(title_widget)
        
        # --- CONFIG CARD ---
        card = QFrame(self)
        card.setObjectName("cardFrame")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 20, 20, 20)
        card_layout.setSpacing(15)
        
        form = QFormLayout()
        form.setSpacing(15)
        
        # 1. Theme Choice
        self.theme_combo = QComboBox(card)
        self.theme_combo.addItems(["Dark Theme", "Light Theme"])
        form.addRow("UI Visual Theme:", self.theme_combo)
        
        # 2. Subnet Range
        self.subnet_profile_combo = QComboBox(card)
        self.subnet_profile_combo.currentIndexChanged.connect(self.on_subnet_profile_selected)
        form.addRow("Subnet Profile (Grouped subnets):", self.subnet_profile_combo)
        
        self.subnet_input = QLineEdit(card)
        self.subnet_input.setPlaceholderText("e.g. 192.168.1.0/24")
        form.addRow("Active Target Subnet (e.g. CIDR):", self.subnet_input)
        
        # 3. Polling Frequency
        self.polling_combo = QComboBox(card)
        self.polling_combo.addItem("10 Seconds (Aggressive)", 10)
        self.polling_combo.addItem("15 Seconds (Normal)", 15)
        self.polling_combo.addItem("30 Seconds (Conservative)", 30)
        self.polling_combo.addItem("60 Seconds (Enterprise)", 60)
        form.addRow("Live Monitoring Ping Frequency:", self.polling_combo)
        
        # 4. Notifications Enable
        self.notify_chk = QCheckBox("Enable desktop alert notification balloons", card)
        form.addRow("Desktop Alerts:", self.notify_chk)
        
        # 5. Alert notification webhooks
        form.addRow(QLabel("<b>Alert Integrations (Premium):</b>"))
        
        self.discord_input = QLineEdit(card)
        self.discord_input.setPlaceholderText("https://discord.com/api/webhooks/...")
        form.addRow("Discord Webhook URL:", self.discord_input)
        
        self.slack_input = QLineEdit(card)
        self.slack_input.setPlaceholderText("https://hooks.slack.com/services/...")
        form.addRow("Slack Webhook URL:", self.slack_input)
        
        self.smtp_server_input = QLineEdit(card)
        self.smtp_server_input.setPlaceholderText("e.g. smtp.gmail.com")
        form.addRow("SMTP Outbound Server:", self.smtp_server_input)
        
        self.smtp_port_input = QLineEdit(card)
        self.smtp_port_input.setPlaceholderText("e.g. 587 or 465")
        form.addRow("SMTP Port:", self.smtp_port_input)
        
        self.smtp_user_input = QLineEdit(card)
        self.smtp_user_input.setPlaceholderText("SMTP Login User")
        form.addRow("SMTP User:", self.smtp_user_input)
        
        self.smtp_pass_input = QLineEdit(card)
        self.smtp_pass_input.setPlaceholderText("SMTP Password")
        self.smtp_pass_input.setEchoMode(QLineEdit.Password)
        form.addRow("SMTP Password:", self.smtp_pass_input)
        
        self.recipient_email_input = QLineEdit(card)
        self.recipient_email_input.setPlaceholderText("email@example.com")
        form.addRow("Recipient Email Address:", self.recipient_email_input)
        
        card_layout.addLayout(form)
        
        # Save Button
        self.save_btn = QPushButton("💾 Save Application Settings", card)
        self.save_btn.setObjectName("primaryButton")
        self.save_btn.clicked.connect(self.save_settings)
        card_layout.addWidget(self.save_btn)
        
        # Result status
        self.status_lbl = QLabel("", card)
        self.status_lbl.setStyleSheet("font-weight: bold; font-size: 12px; margin-top: 5px;")
        card_layout.addWidget(self.status_lbl)
        
        layout.addWidget(card)
        layout.addStretch()

    def showEvent(self, event):
        # Load settings values into UI fields dynamically when shown
        self.load_subnet_profiles()
        
        if hasattr(self.main_win, "config"):
            cfg = self.main_win.config
            theme = cfg.get("theme", "dark")
            self.theme_combo.setCurrentIndex(0 if theme == "dark" else 1)
            
            self.subnet_input.setText(cfg.get("subnet") or self.main_win.scanner.subnet or "")
            
            interval = cfg.get("monitor_interval", 15)
            idx = self.polling_combo.findData(interval)
            if idx >= 0:
                self.polling_combo.setCurrentIndex(idx)
                
            self.notify_chk.setChecked(cfg.get("notifications_enabled", True))
            
            # Load Webhook/SMTP settings
            try:
                web_settings = self.db.get_webhook_settings()
                if web_settings:
                    self.discord_input.setText(web_settings.get("DiscordWebhook") or "")
                    self.slack_input.setText(web_settings.get("SlackWebhook") or "")
                    self.smtp_server_input.setText(web_settings.get("SMTPServer") or "")
                    self.smtp_port_input.setText(str(web_settings.get("SMTPPort") or 587))
                    self.smtp_user_input.setText(web_settings.get("SMTPUser") or "")
                    self.smtp_pass_input.setText(web_settings.get("SMTPPass") or "")
                    self.recipient_email_input.setText(web_settings.get("RecipientEmail") or "")
            except Exception as e:
                logger.error(f"Error loading webhook settings in UI: {e}")
            
        super().showEvent(event)

    def load_subnet_profiles(self):
        # Populate custom subnet profiles dropdown
        self.subnet_profile_combo.blockSignals(True)
        self.subnet_profile_combo.clear()
        self.subnet_profile_combo.addItem("-- Create / Select Subnet Group --", "")
        
        try:
            subnets = self.db.get_subnets()
            for s in subnets:
                self.subnet_profile_combo.addItem(f"Subnet: {s}", s)
        except Exception as e:
            logger.error(f"Error loading subnet profiles: {e}")
            
        self.subnet_profile_combo.blockSignals(False)

    @Slot(int)
    def on_subnet_profile_selected(self, index):
        subnet = self.subnet_profile_combo.itemData(index)
        if subnet:
            self.subnet_input.setText(subnet)

    @Slot()
    def save_settings(self):
        theme = "dark" if self.theme_combo.currentIndex() == 0 else "light"
        subnet = self.subnet_input.text().strip()
        interval = self.polling_combo.currentData()
        notify = self.notify_chk.isChecked()
        
        try:
            # 1. Update config serializer
            if hasattr(self.main_win, "config"):
                cfg = self.main_win.config
                cfg.set("theme", theme)
                cfg.set("subnet", subnet)
                cfg.set("monitor_interval", interval)
                cfg.set("notifications_enabled", notify)
                
            # 2. Save Webhook/SMTP settings
            try:
                port_val = 587
                try:
                    port_val = int(self.smtp_port_input.text().strip())
                except ValueError:
                    pass
                    
                settings_dict = {
                    "DiscordWebhook": self.discord_input.text().strip(),
                    "SlackWebhook": self.slack_input.text().strip(),
                    "SMTPServer": self.smtp_server_input.text().strip(),
                    "SMTPPort": port_val,
                    "SMTPUser": self.smtp_user_input.text().strip(),
                    "SMTPPass": self.smtp_pass_input.text().strip(),
                    "RecipientEmail": self.recipient_email_input.text().strip()
                }
                self.db.save_webhook_settings(settings_dict)
            except Exception as e:
                logger.error(f"Error saving webhook configuration to DB: {e}")
            
            # 2. Apply theme immediately
            self.main_win.apply_theme(theme)
            
            # 3. Apply subnet to scanner
            if subnet:
                self.main_win.scanner.subnet = subnet
                self.main_win.update_network_info()
            
            # 4. Apply interval to Ping Monitor
            self.main_win.ping_mon.interval = interval
            
            # 5. Apply notifications setting to Alert Manager
            self.alert_mgr.toggle_desktop_notifications(notify)
            
            self.status_lbl.setText("🟢 Settings saved and applied successfully.")
            self.status_lbl.setStyleSheet("color: #00C853; font-weight: bold;")
            logger.info("Application configuration settings saved.")
            self.load_subnet_profiles()
        except Exception as e:
            self.status_lbl.setText(f"🔴 Error saving settings: {e}")
            self.status_lbl.setStyleSheet("color: #F44336; font-weight: bold;")
            logger.error(f"Error applying config changes: {e}")

        # Update checker section
        card_layout = self.layout().itemAt(1).widget().layout() # Get main config card layout
        
        # Add separator line
        sep = QFrame(self)
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background-color: #3A3A3A;")
        
        # Add client updater widget
        update_lbl = QLabel("<b>Software Updates:</b>", self)
        update_row = QHBoxLayout()
        self.update_status_lbl = QLabel("Current version: 1.0.0 (Check connection)", self)
        self.check_update_btn = QPushButton("📡 Check for Updates", self)
        self.check_update_btn.clicked.connect(self.check_updates)
        update_row.addWidget(self.update_status_lbl)
        update_row.addStretch()
        update_row.addWidget(self.check_update_btn)
        
        # Append only if not already appended
        if not hasattr(self, "update_appended"):
            card_layout.addWidget(sep)
            card_layout.addWidget(update_lbl)
            card_layout.addLayout(update_row)
            self.update_appended = True

    @Slot()
    def check_updates(self):
        self.check_update_btn.setEnabled(False)
        self.update_status_lbl.setText("Checking for updates on repository...")
        
        self.update_worker = UpdateCheckerWorker("1.0.0")
        self.update_worker.update_checked.connect(self.on_update_checked)
        self.update_worker.start()

    @Slot(bool, str, str)
    def on_update_checked(self, is_available, latest_version, changelog):
        self.check_update_btn.setEnabled(True)
        if is_available:
            self.update_status_lbl.setText(f"🔥 Update Available: v{latest_version}! Changelog: {changelog}")
            self.update_status_lbl.setStyleSheet("color: #FFC107; font-weight: bold;")
        else:
            self.update_status_lbl.setText(f"🟢 Running latest version (v1.0.0).")
            self.update_status_lbl.setStyleSheet("color: #00C853;")
