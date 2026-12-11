from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QFrame
)
from PySide6.QtCore import Qt, Slot
from loguru import logger

class LoginDialog(QDialog):
    def __init__(self, db_manager, parent=None):
        super().__init__(parent)
        self.db = db_manager
        self.authenticated_user = None
        self.authenticated_role = None
        
        self.setWindowTitle("NetWatch Pro - Administrator Login")
        self.setFixedSize(380, 320)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        
        # Check and seed default admin user if none exists
        self.seed_default_user()
        self.setup_ui()

    def seed_default_user(self):
        try:
            count = self.db.get_user_count()
            if count == 0:
                # Seed default administrator credentials
                self.db.add_user("admin", "admin", "Admin")
                self.db.add_user("operator", "operator", "Operator")
                self.db.add_user("auditor", "auditor", "Auditor")
                logger.info("Default RBAC users seeded: admin, operator, auditor.")
                self.first_run_notice = True
            else:
                self.first_run_notice = False
        except Exception as e:
            logger.error(f"Error seeding default users: {e}")
            self.first_run_notice = False

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # Style sheet override for dark login theme
        self.setStyleSheet("""
            QDialog {
                background-color: #121212;
            }
            QLabel {
                color: #FFFFFF;
            }
            QLineEdit {
                background-color: #242424;
                border: 1px solid #3A3A3A;
                border-radius: 4px;
                padding: 8px 10px;
                color: #FFFFFF;
            }
            QLineEdit:focus {
                border: 1px solid #00B0FF;
            }
            QPushButton {
                background-color: #00B0FF;
                color: #FFFFFF;
                border: none;
                border-radius: 4px;
                padding: 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0081CB;
            }
        """)

        # Logo / Title
        title_lbl = QLabel("💻 NetWatch Pro", self)
        title_lbl.setStyleSheet("font-size: 22px; font-weight: bold; color: #00C853; text-align: center; margin-bottom: 5px;")
        title_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(title_lbl)
        
        subtitle_lbl = QLabel("Authentication Required", self)
        subtitle_lbl.setStyleSheet("font-size: 12px; color: #888888; margin-bottom: 10px;")
        subtitle_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle_lbl)

        # First run notice
        if self.first_run_notice:
            notice = QFrame(self)
            notice.setStyleSheet("background-color: #242424; border: 1px solid #FFC107; border-radius: 4px;")
            nl = QVBoxLayout(notice)
            nl.setContentsMargins(8, 8, 8, 8)
            lbl = QLabel("First Boot Seeded Default Accounts:\n• admin / admin (Admin)\n• operator / operator (Operator)\n• auditor / auditor (Auditor)", notice)
            lbl.setStyleSheet("color: #FFC107; font-size: 11px; line-height: 1.4;")
            nl.addWidget(lbl)
            layout.addWidget(notice)

        # Fields
        self.username_input = QLineEdit(self)
        self.username_input.setPlaceholderText("Username")
        layout.addWidget(self.username_input)
        
        self.password_input = QLineEdit(self)
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.returnPressed.connect(self.attempt_login)
        layout.addWidget(self.password_input)
        
        # Error Label
        self.error_lbl = QLabel("", self)
        self.error_lbl.setStyleSheet("color: #F44336; font-size: 12px; font-weight: bold;")
        self.error_lbl.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.error_lbl)
        
        # Login Button
        self.login_btn = QPushButton("🔓 Authenticate", self)
        self.login_btn.clicked.connect(self.attempt_login)
        layout.addWidget(self.login_btn)

    @Slot()
    def attempt_login(self):
        username = self.username_input.text().strip()
        password = self.password_input.text().strip()
        
        if not username or not password:
            self.error_lbl.setText("Fields cannot be empty.")
            return
            
        try:
            user = self.db.verify_user(username, password)
            if user:
                self.authenticated_user = user["Username"]
                self.authenticated_role = user["Role"]
                logger.info(f"User {username} authenticated successfully (Role: {user['Role']})")
                self.accept()
            else:
                self.error_lbl.setText("Invalid username or password.")
                logger.warning(f"Failed login attempt for username: {username}")
        except Exception as e:
            self.error_lbl.setText(f"Database error: {e}")
            logger.error(f"Error checking verification: {e}")
