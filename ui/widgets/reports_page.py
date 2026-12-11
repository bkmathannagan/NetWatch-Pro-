import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QLineEdit, QCheckBox, QFileDialog, QFileDialog
)
from PySide6.QtCore import Qt, Slot
from loguru import logger

from modules.reports.generator import ReportGenerator

class ReportsPage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        self.generator = ReportGenerator(self.db)
        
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
        
        self.title_lbl = QLabel("Reports Exporter", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Generate network audits, inventory spreadsheets, and HTML monitoring summaries.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        layout.addWidget(title_widget)
        
        # --- EXPORT CONFIG PANEL ---
        card = QFrame(self)
        card.setObjectName("cardFrame")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(20, 20, 20, 20)
        card_layout.setSpacing(15)
        
        # 1. Output Format Choice
        card_layout.addWidget(QLabel("<b>1. Choose Export Formats:</b>", card))
        formats_row = QHBoxLayout()
        self.pdf_chk = QCheckBox("PDF Summary Audit (ReportLab styled)", card)
        self.pdf_chk.setChecked(True)
        self.csv_chk = QCheckBox("CSV Spreadsheet (Devices Inventory)", card)
        self.csv_chk.setChecked(True)
        self.html_chk = QCheckBox("HTML Interactive Dashboard (Bootstrap styled)", card)
        self.html_chk.setChecked(True)
        formats_row.addWidget(self.pdf_chk)
        formats_row.addWidget(self.csv_chk)
        formats_row.addWidget(self.html_chk)
        card_layout.addLayout(formats_row)
        
        # 2. Output File Path Config
        card_layout.addWidget(QLabel("<b>2. Target Directory & Filename:</b>", card))
        
        path_row = QHBoxLayout()
        self.path_input = QLineEdit(card)
        # Default target path to Windows Desktop
        desktop_dir = os.path.join(os.path.expanduser("~"), "Desktop")
        if not os.path.exists(desktop_dir):
            desktop_dir = os.path.abspath(".")
        self.path_input.setText(desktop_dir)
        path_row.addWidget(self.path_input, 4)
        
        self.browse_btn = QPushButton("📁 Browse...", card)
        self.browse_btn.clicked.connect(self.browse_folder)
        path_row.addWidget(self.browse_btn, 1)
        card_layout.addLayout(path_row)
        
        name_row = QHBoxLayout()
        name_row.addWidget(QLabel("Base Filename:", card))
        self.name_input = QLineEdit(card)
        self.name_input.setText("NetWatchPro_Audit_Report")
        name_row.addWidget(self.name_input)
        card_layout.addLayout(name_row)
        
        # 3. Export trigger
        self.export_btn = QPushButton("📋 Export Reports", card)
        self.export_btn.setObjectName("primaryButton")
        self.export_btn.clicked.connect(self.export_reports)
        card_layout.addWidget(self.export_btn)
        
        # Output result status
        self.status_lbl = QLabel("", card)
        self.status_lbl.setStyleSheet("font-weight: bold; font-size: 12px; margin-top: 5px;")
        card_layout.addWidget(self.status_lbl)
        
        layout.addWidget(card)
        layout.addStretch()

    @Slot()
    def browse_folder(self):
        dir_path = QFileDialog.getExistingDirectory(self, "Select Output Directory", self.path_input.text())
        if dir_path:
            self.path_input.setText(dir_path)

    @Slot()
    def export_reports(self):
        target_dir = self.path_input.text().strip()
        filename = self.name_input.text().strip()
        
        if not os.path.exists(target_dir):
            self.status_lbl.setText("🔴 Error: Selected output directory does not exist.")
            self.status_lbl.setStyleSheet("color: #F44336; font-weight: bold;")
            return
            
        if not filename:
            self.status_lbl.setText("🔴 Error: Please specify a filename.")
            self.status_lbl.setStyleSheet("color: #F44336; font-weight: bold;")
            return

        success_formats = []
        
        # 1. PDF
        if self.pdf_chk.isChecked():
            pdf_path = os.path.join(target_dir, f"{filename}.pdf")
            if self.generator.generate_pdf_report(pdf_path):
                success_formats.append("PDF")
                
        # 2. CSV
        if self.csv_chk.isChecked():
            csv_path = os.path.join(target_dir, f"{filename}.csv")
            if self.generator.generate_csv_report(csv_path):
                success_formats.append("CSV")
                
        # 3. HTML
        if self.html_chk.isChecked():
            html_path = os.path.join(target_dir, f"{filename}.html")
            if self.generator.generate_html_report(html_path):
                success_formats.append("HTML")

        if success_formats:
            self.status_lbl.setText(f"🟢 Successfully exported formats: {', '.join(success_formats)}")
            self.status_lbl.setStyleSheet("color: #00C853; font-weight: bold;")
            logger.info(f"Reports exported successfully: {success_formats}")
        else:
            self.status_lbl.setText("🔴 Error: No formats selected or export failed.")
            self.status_lbl.setStyleSheet("color: #F44336; font-weight: bold;")
