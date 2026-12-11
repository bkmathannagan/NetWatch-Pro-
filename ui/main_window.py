import sys
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, 
    QFrame, QListWidget, QStackedWidget, QLabel, QPushButton, QSizePolicy
)
from PySide6.QtCore import Qt, Slot
from loguru import logger

from ui.themes import get_stylesheet
from ui.dashboard.dashboard_page import DashboardPage
from ui.widgets.device_list_page import DeviceListPage
from ui.widgets.topology_map_page import TopologyMapPage
from ui.widgets.port_scanner_page import PortScannerPage
# We can create a simple container or import directly
from ui.widgets.wifi_analyzer_page import WiFiAnalyzerPage
from ui.widgets.speed_test_page import SpeedTestPage
from ui.widgets.alerts_page import AlertsPage
from ui.widgets.reports_page import ReportsPage
from ui.widgets.remote_tools_page import RemoteToolsPage
from ui.widgets.settings_page import SettingsPage
from ui.widgets.plugins_page import PluginsPage

class AboutPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)
        
        card = QFrame(self)
        card.setObjectName("cardFrame")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 30, 30, 30)
        card_layout.setAlignment(Qt.AlignCenter)
        
        logo = QLabel("💻 NetWatch Pro", self)
        logo.setStyleSheet("font-size: 28px; font-weight: bold; color: #00C853; margin-bottom: 10px;")
        
        tagline = QLabel("Professional Network Discovery, Monitoring & Security Suite", self)
        tagline.setStyleSheet("font-size: 14px; font-weight: 500; color: #B0B0B0; margin-bottom: 20px;")
        
        version = QLabel(
            "Version: 1.0.0 (Stable)\n"
            "Platform: Windows 10/11\n"
            "Language: Python 3.12+ (PySide6)\n"
            "Company Name: M Designs\n"
            "Website: https://mdesignsrmd.com/\n"
            "Developer: B.K.Mathan Nagan MCA., ME.", 
            self
        )
        version.setAlignment(Qt.AlignCenter)
        version.setStyleSheet("line-height: 1.6; color: #FFFFFF; margin-bottom: 20px;")
        
        copyright_lbl = QLabel("© 2026 NetWatch Pro. All rights reserved.", self)
        copyright_lbl.setStyleSheet("color: #777777; font-size: 11px;")
        
        card_layout.addWidget(logo)
        card_layout.addWidget(tagline)
        card_layout.addWidget(version)
        card_layout.addWidget(copyright_lbl)
        
        layout.addWidget(card)

class MainWindow(QMainWindow):
    def __init__(self, db_manager, scanner, alert_mgr, ping_mon, sys_mon, scanner_sched, username="Admin", role="Admin"):
        super().__init__()
        self.db = db_manager
        self.scanner = scanner
        self.alert_mgr = alert_mgr
        self.ping_mon = ping_mon
        self.sys_mon = sys_mon
        self.scanner_sched = scanner_sched
        self.current_user = username
        self.current_role = role
        
        self.setWindowTitle("NetWatch Pro - Professional Network Discovery & Security Suite")
        self.resize(1200, 800)
        
        # Load theme setting
        self.current_theme = "dark"
        self.setup_ui()
        self.apply_theme(self.current_theme)
        self.apply_rbac_rules()

    def setup_ui(self):
        # Central widget and horizontal main layout
        central_widget = QWidget(self)
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # --- LEFT SIDEBAR ---
        sidebar = QFrame(self)
        sidebar.setObjectName("sidebarFrame")
        sidebar.setFixedWidth(240)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        
        # Logo Section
        logo_container = QWidget(sidebar)
        logo_container.setFixedHeight(70)
        logo_layout = QVBoxLayout(logo_container)
        logo_layout.setAlignment(Qt.AlignCenter)
        
        logo_label = QLabel("💻 NetWatch Pro", logo_container)
        logo_label.setStyleSheet("font-size: 20px; font-weight: bold; color: #00C853;")
        logo_layout.addWidget(logo_label)
        
        # Menu List
        self.menu_list = QListWidget(sidebar)
        self.menu_list.setObjectName("sidebarMenu")
        self.menu_list.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.menu_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        
        menu_items = [
            "📊  Dashboard",
            "🔍  Network Discovery",
            "👥  People & Presence",
            "🕵️‍♂️  Activity Monitor",
            "🗺  Topology Map",
            "🔌  Port Scanner",
            "📶  WiFi Analyzer",
            "⚡  Speed Test",
            "🧩  Plugins",
            "🛠  Remote Tools",
            "⚠️  Alerts",
            "📋  Reports",
            "⚙  Settings",
            "ℹ  About"
        ]
        self.menu_list.addItems(menu_items)
        self.menu_list.setCurrentRow(0)
        self.menu_list.currentRowChanged.connect(self.switch_page)
        
        # Sidebar Status Panel
        status_panel = QFrame(sidebar)
        status_panel.setObjectName("statusPanel")
        status_panel.setStyleSheet("border-top: 1px solid #3A3A3A; padding: 15px;")
        status_layout = QVBoxLayout(status_panel)
        
        self.local_ip_lbl = QLabel("IP: Detecting...", status_panel)
        self.local_ip_lbl.setStyleSheet("color: #B0B0B0; font-size: 11px;")
        
        self.subnet_lbl = QLabel("Subnet: Detecting...", status_panel)
        self.subnet_lbl.setStyleSheet("color: #B0B0B0; font-size: 11px;")
        
        self.user_lbl = QLabel(f"User: {self.current_user} ({self.current_role})", status_panel)
        self.user_lbl.setStyleSheet("color: #00B0FF; font-size: 11px; font-weight: bold;")
        
        self.service_status_lbl = QLabel("🟢 Monitoring Engine Active", status_panel)
        self.service_status_lbl.setStyleSheet("color: #00C853; font-size: 11px; font-weight: bold; margin-top: 5px;")
        
        status_layout.addWidget(self.local_ip_lbl)
        status_layout.addWidget(self.subnet_lbl)
        status_layout.addWidget(self.user_lbl)
        status_layout.addWidget(self.service_status_lbl)
        
        # Build Sidebar
        sidebar_layout.addWidget(logo_container)
        sidebar_layout.addWidget(self.menu_list, 1)
        sidebar_layout.addWidget(status_panel)
        
        # --- RIGHT CONTENT STACKED WIDGET ---
        self.content_stack = QStackedWidget(self)
        
        # Page 0: Dashboard
        self.dashboard_page = DashboardPage(self.db, self.scanner, self.sys_mon, self)
        self.content_stack.addWidget(self.dashboard_page)
        
        # Page 1: Devices (Network Discovery)
        self.device_list_page = DeviceListPage(self.db, self.scanner, self)
        self.content_stack.addWidget(self.device_list_page)
        
        # Page 2: People & Presence
        from ui.widgets.presence_page import PresencePage
        self.presence_page = PresencePage(self.db, self)
        self.content_stack.addWidget(self.presence_page)
        
        # Page 3: Activity Monitor
        from ui.widgets.activity_page import ActivityPage
        self.activity_page = ActivityPage(self)
        self.content_stack.addWidget(self.activity_page)
        
        # Page 4: Topology Map
        self.topology_page = TopologyMapPage(self.db, self)
        self.content_stack.addWidget(self.topology_page)
        
        # Page 3: Port Scanner
        self.port_scanner_page = PortScannerPage(self.db, self)
        self.content_stack.addWidget(self.port_scanner_page)
        
        # Page 3: WiFi Analyzer
        self.wifi_analyzer_page = WiFiAnalyzerPage(self)
        self.content_stack.addWidget(self.wifi_analyzer_page)
        
        # Page 4: Speed Test
        self.speed_test_page = SpeedTestPage(self.db, self)
        self.content_stack.addWidget(self.speed_test_page)
        
        # Page 5: Remote Tools
        self.remote_tools_page = RemoteToolsPage(self.db, self)
        self.content_stack.addWidget(self.remote_tools_page)
        
        # Page 6: Plugins
        self.plugins_page = PluginsPage(self.db, self)
        self.content_stack.addWidget(self.plugins_page)
        
        # Page 7: Alerts
        self.alerts_page = AlertsPage(self.db, self)
        self.content_stack.addWidget(self.alerts_page)
        
        # Page 7: Reports
        self.reports_page = ReportsPage(self.db, self)
        self.content_stack.addWidget(self.reports_page)
        
        # Page 8: Settings
        self.settings_page = SettingsPage(self.db, self.alert_mgr, self)
        self.content_stack.addWidget(self.settings_page)
        
        # Page 9: About
        self.about_page = AboutPage(self)
        self.content_stack.addWidget(self.about_page)
        
        # Assemble Main Layout
        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.content_stack)
        
        # Update local interface displays in sidebar
        self.update_network_info()

    def update_network_info(self):
        ip = self.scanner.local_ip
        sub = self.scanner.subnet
        if ip:
            self.local_ip_lbl.setText(f"IP: {ip}")
            self.subnet_lbl.setText(f"Subnet: {sub}")
        else:
            self.local_ip_lbl.setText("IP: Disconnected")
            self.subnet_lbl.setText("Subnet: None")

    @Slot(int)
    def switch_page(self, index):
        self.content_stack.setCurrentIndex(index)
        logger.debug(f"Switched content view to page index: {index}")

    def apply_theme(self, theme_name):
        self.current_theme = theme_name
        qss = get_stylesheet(theme_name)
        self.setStyleSheet(qss)
        
        # Notify sub-pages if they require custom styling changes (e.g. PyQtGraph plot colors)
        self.dashboard_page.update_theme_colors(theme_name)
        
        # Stylize status bar borders based on theme
        border_col = "#3A3A3A" if theme_name == "dark" else "#DEE2E6"
        # We can dynamically style status bar
        status_widget = self.findChild(QFrame, "statusPanel")
        if status_widget:
            status_widget.setStyleSheet(f"border-top: 1px solid {border_col}; padding: 15px;")
            
        logger.info(f"Global application theme changed to: {theme_name}")

    def apply_rbac_rules(self):
        logger.info(f"Applying Role-Based Access Control rules for role: {self.current_role}")
        
        if self.current_role == "Operator":
            # Operator: cannot change settings or resolve alerts
            self.settings_page.save_btn.setEnabled(False)
            self.settings_page.save_btn.setText("🔒 Settings Locked (Operator Role)")
            self.settings_page.save_btn.setStyleSheet("background-color: #555555; color: #888888;")
            self.alerts_page.resolve_all_btn.setEnabled(False)
            self.alerts_page.resolve_all_btn.setText("🔒 Resolving Locked (Operator)")
            
        elif self.current_role == "Auditor":
            # Auditor: read-only access
            self.settings_page.save_btn.setEnabled(False)
            self.settings_page.save_btn.setText("🔒 Settings Locked (Auditor Role)")
            self.settings_page.save_btn.setStyleSheet("background-color: #555555; color: #888888;")
            self.alerts_page.resolve_all_btn.setEnabled(False)
            self.alerts_page.resolve_all_btn.setText("🔒 Resolving Locked (Auditor)")
            
            # Disable discovery sweep
            self.device_list_page.scan_btn.setEnabled(False)
            self.device_list_page.scan_btn.setText("🔒 Scan Locked (Auditor)")
            self.device_list_page.scan_btn.setStyleSheet("background-color: #555555; color: #888888;")
            
            # Disable port scan
            self.port_scanner_page.scan_btn.setEnabled(False)
            self.port_scanner_page.scan_btn.setText("🔒 Scan Locked (Auditor)")
            self.port_scanner_page.scan_btn.setStyleSheet("background-color: #555555; color: #888888;")
            
            # Disable speed test
            self.speed_test_page.test_btn.setEnabled(False)
            self.speed_test_page.test_btn.setText("🔒 Test Locked (Auditor)")
            self.speed_test_page.test_btn.setStyleSheet("background-color: #555555; color: #888888;")
            
            # Disable wifi analyzer
            self.wifi_analyzer_page.scan_btn.setEnabled(False)
            self.wifi_analyzer_page.scan_btn.setText("🔒 Scan Locked (Auditor)")
            self.wifi_analyzer_page.scan_btn.setStyleSheet("background-color: #555555; color: #888888;")
            
            # Disable remote tools
            self.remote_tools_page.wol_btn.setEnabled(False)
            self.remote_tools_page.wol_btn.setText("🔒 Wake-on-LAN Locked (Auditor)")
            self.remote_tools_page.wol_btn.setStyleSheet("background-color: #555555; color: #888888;")
            self.remote_tools_page.ssh_btn.setEnabled(False)
            self.remote_tools_page.rdp_btn.setEnabled(False)
            
            # Disable presence configuration
            self.presence_page.add_profile_btn.setEnabled(False)
            self.presence_page.link_btn.setEnabled(False)
            self.presence_page.delete_profile_btn.setEnabled(False)
            self.presence_page.name_input.setEnabled(False)
            self.presence_page.device_combo.setEnabled(False)
            self.presence_page.add_profile_btn.setText("🔒 Locked")
            self.presence_page.link_btn.setText("🔒 Assignment Locked (Auditor)")
            self.presence_page.delete_profile_btn.setText("🔒 Removal Locked")

    def closeEvent(self, event):
        # Clean shutdown of threads when window is closed
        logger.info("MainWindow closing, stopping background threads...")
        self.ping_mon.stop()
        self.sys_mon.stop()
        self.scanner_sched.stop()
        if hasattr(self, "activity_page") and hasattr(self.activity_page, "monitor_worker"):
            self.activity_page.monitor_worker.stop()
            self.activity_page.monitor_worker.wait()
        if hasattr(self, "passive_snif"):
            self.passive_snif.stop()
            self.passive_snif.wait()
        event.accept()
