import sys
import os
from PySide6.QtWidgets import QApplication
from loguru import logger

# Configure Logging
log_dir = "logs"
os.makedirs(log_dir, exist_ok=True)
logger.add(
    os.path.join(log_dir, "netwatch.log"),
    rotation="10 MB",
    retention="10 days",
    level="INFO",
    encoding="utf-8"
)

# Core imports
from database.db_manager import DBManager
from config.settings import AppSettings
from modules.discovery.scanner import NetworkScanner
from modules.discovery.scanner_scheduler import NetworkScannerScheduler
from modules.alerts.manager import AlertManager
from modules.monitoring.ping_monitor import PingMonitor
from services.sys_monitor import SystemMonitor
from ui.dialogs.login_dialog import LoginDialog
from ui.main_window import MainWindow
from modules.security.passive_sniffer import PassiveSniffer

def main():
    logger.info("=========================================")
    logger.info("Initializing NetWatch Pro Application...")
    logger.info("=========================================")
    
    # 1. Create Qt Application
    app = QApplication(sys.argv)
    app.setApplicationName("NetWatch Pro")
    app.setApplicationVersion("1.0.0")
    
    # 2. Instantiate Config Manager
    config = AppSettings()
    
    # 3. Instantiate Database Manager
    db_manager = DBManager()
    
    # 4. Instantiate Discovery Scanner
    subnet_setting = config.get("subnet")
    scanner = NetworkScanner(subnet=subnet_setting if subnet_setting else None)
    
    # 5. Instantiate Alert Manager
    alert_mgr = AlertManager(db_manager)
    alert_mgr.toggle_desktop_notifications(config.get("notifications_enabled", True))
    
    # 6. Instantiate Background Services (stored, but not started yet)
    interval = config.get("monitor_interval", 15)
    ping_mon = PingMonitor(db_manager, alert_mgr, interval_seconds=interval)
    sys_mon = SystemMonitor(db_manager)
    scanner_sched = NetworkScannerScheduler(db_manager, scanner, alert_mgr, interval_seconds=600)
    passive_snif = PassiveSniffer(db_manager)
    
    # 7. Prompt Administrator Authentication Dialog
    login_dlg = LoginDialog(db_manager)
    if login_dlg.exec() != LoginDialog.Accepted:
        logger.info("Login cancelled by user. Terminating process.")
        sys.exit(0)
        
    username = login_dlg.authenticated_user
    role = login_dlg.authenticated_role
    
    # 8. Start background monitoring threads after login succeeds
    ping_mon.start()
    sys_mon.start()
    scanner_sched.start()
    passive_snif.start()
    
    # 9. Create & Launch Main GUI Window with role parameters
    main_window = MainWindow(db_manager, scanner, alert_mgr, ping_mon, sys_mon, scanner_sched, username, role)
    main_window.passive_snif = passive_snif
    # Attach config for settings page
    main_window.config = config
    
    # Apply initial configured theme
    theme_name = config.get("theme", "dark")
    main_window.apply_theme(theme_name)
    
    main_window.show()
    
    # 10. Run Application Loop
    exit_code = app.exec()
    logger.info(f"NetWatch Pro exited with code: {exit_code}")
    sys.exit(exit_code)

if __name__ == '__main__':
    main()
