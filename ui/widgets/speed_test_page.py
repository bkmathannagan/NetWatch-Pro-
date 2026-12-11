import urllib.request
import time
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QProgressBar
)
from PySide6.QtCore import Qt, QThread, Signal, Slot
from loguru import logger

class SpeedTestWorker(QThread):
    status_updated = Signal(str)
    progress_updated = Signal(int)
    result_ready = Signal(float, float, float, float) # download_mbps, upload_mbps, ping_ms, jitter_ms

    def run(self):
        try:
            self.status_updated.emit("Measuring Ping Latency & Jitter...")
            self.progress_updated.emit(10)
            ping, jitter = self.test_latency()
            
            self.status_updated.emit("Testing Download Speed (Cloudflare CDN)...")
            self.progress_updated.emit(30)
            download = self.test_download()
            
            self.status_updated.emit("Testing Upload Speed...")
            self.progress_updated.emit(70)
            upload = self.test_upload()
            
            self.progress_updated.emit(100)
            self.status_updated.emit("Speed Test Completed.")
            self.result_ready.emit(download, upload, ping, jitter)
            
        except Exception as e:
            logger.error(f"Error during speed test execution: {e}")
            self.status_updated.emit("Speed Test Failed.")
            self.result_ready.emit(0.0, 0.0, 0.0, 0.0)

    def test_latency(self):
        url = "https://speed.cloudflare.com"
        pings = []
        for i in range(5):
            t1 = time.time()
            try:
                req = urllib.request.Request(url, method="HEAD")
                with urllib.request.urlopen(req, timeout=2.0) as r:
                    pass
                pings.append((time.time() - t1) * 1000.0) # to ms
            except Exception as ex:
                logger.debug(f"Ping probe failed: {ex}")
            time.sleep(0.1)
            
        if not pings:
            return 0.0, 0.0
            
        avg_ping = sum(pings) / len(pings)
        diffs = [abs(pings[i] - pings[i-1]) for i in range(1, len(pings))]
        avg_jitter = sum(diffs) / len(diffs) if diffs else 0.0
        return avg_ping, avg_jitter

    def test_download(self):
        # 10MB test file from Cloudflare
        url = "https://speed.cloudflare.com/__down?bytes=10000000"
        try:
            start_time = time.time()
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            
            with urllib.request.urlopen(req, timeout=8.0) as response:
                total_bytes = 0
                chunk_size = 65536 # 64KB
                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    
                    # Update progress slider dynamically between 30% and 70%
                    progress = 30 + int((total_bytes / 10000000) * 40)
                    self.progress_updated.emit(min(70, progress))
                    
            duration = time.time() - start_time
            if duration <= 0:
                duration = 0.1
            mbps = (total_bytes * 8) / duration / 1_000_000.0
            return mbps
        except Exception as e:
            logger.error(f"Download speed test error: {e}")
            return 0.0

    def test_upload(self):
        url = "https://speed.cloudflare.com/__up"
        # 4MB payload
        payload_size = 4000000
        data = b"0" * payload_size
        
        try:
            start_time = time.time()
            req = urllib.request.Request(
                url, 
                data=data, 
                method="POST", 
                headers={
                    'User-Agent': 'Mozilla/5.0',
                    'Content-Type': 'application/octet-stream'
                }
            )
            self.progress_updated.emit(80)
            with urllib.request.urlopen(req, timeout=8.0) as response:
                response.read()
            self.progress_updated.emit(95)
            
            duration = time.time() - start_time
            if duration <= 0:
                duration = 0.1
            mbps = (payload_size * 8) / duration / 1_000_000.0
            return mbps
        except Exception as e:
            logger.error(f"Upload speed test error: {e}")
            return 0.0

class SpeedTestPage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        
        self.setup_ui()
        self.load_history()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BLOCK ---
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("Speed Test", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Measure your network latency, jitter, download and upload speeds to verify internet quality.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        layout.addWidget(title_widget)
        
        # --- GAUGES PANEL ---
        metrics_layout = QHBoxLayout()
        metrics_layout.setSpacing(15)
        
        # 1. Download Card
        self.dl_card = QFrame(self)
        self.dl_card.setObjectName("cardFrame")
        dlc_layout = QVBoxLayout(self.dl_card)
        dlc_layout.setAlignment(Qt.AlignCenter)
        dlc_layout.addWidget(QLabel("DOWNLOAD SPEED", self.dl_card))
        self.dl_val = QLabel("0.00", self.dl_card)
        self.dl_val.setStyleSheet("font-size: 32px; font-weight: bold; color: #00B0FF; margin: 10px 0;")
        dlc_layout.addWidget(self.dl_val)
        dlc_layout.addWidget(QLabel("Mbps", self.dl_card))
        metrics_layout.addWidget(self.dl_card)
        
        # 2. Upload Card
        self.ul_card = QFrame(self)
        self.ul_card.setObjectName("cardFrame")
        ulc_layout = QVBoxLayout(self.ul_card)
        ulc_layout.setAlignment(Qt.AlignCenter)
        ulc_layout.addWidget(QLabel("UPLOAD SPEED", self.ul_card))
        self.ul_val = QLabel("0.00", self.ul_card)
        self.ul_val.setStyleSheet("font-size: 32px; font-weight: bold; color: #00C853; margin: 10px 0;")
        ulc_layout.addWidget(self.ul_val)
        ulc_layout.addWidget(QLabel("Mbps", self.ul_card))
        metrics_layout.addWidget(self.ul_card)
        
        # 3. Latency / Ping Card
        self.ping_card = QFrame(self)
        self.ping_card.setObjectName("cardFrame")
        pc_layout = QVBoxLayout(self.ping_card)
        pc_layout.setAlignment(Qt.AlignCenter)
        pc_layout.addWidget(QLabel("LATENCY / PING", self.ping_card))
        self.ping_val = QLabel("0.0", self.ping_card)
        self.ping_val.setStyleSheet("font-size: 32px; font-weight: bold; color: #FFFFFF; margin: 10px 0;")
        pc_layout.addWidget(self.ping_val)
        self.jitter_lbl = QLabel("Jitter: 0.0 ms", self.ping_card)
        self.jitter_lbl.setStyleSheet("color: #888888; font-size: 11px;")
        pc_layout.addWidget(self.jitter_lbl)
        metrics_layout.addWidget(self.ping_card)
        
        layout.addLayout(metrics_layout)
        
        # --- TRIGGER & PROGRESS ---
        run_card = QFrame(self)
        run_card.setObjectName("cardFrame")
        rc_layout = QVBoxLayout(run_card)
        rc_layout.setContentsMargins(15, 15, 15, 15)
        
        top_row = QHBoxLayout()
        self.status_lbl = QLabel("Ready to test network speed.", run_card)
        self.test_btn = QPushButton("⚡ Start Speed Test", run_card)
        self.test_btn.setObjectName("primaryButton")
        self.test_btn.clicked.connect(self.start_test)
        top_row.addWidget(self.status_lbl)
        top_row.addStretch()
        top_row.addWidget(self.test_btn)
        rc_layout.addLayout(top_row)
        
        self.progress_bar = QProgressBar(run_card)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(12)
        rc_layout.addWidget(self.progress_bar)
        
        layout.addWidget(run_card)
        
        # --- HISTORY TABLE ---
        hist_card = QFrame(self)
        hist_card.setObjectName("cardFrame")
        hc_layout = QVBoxLayout(hist_card)
        hc_layout.addWidget(QLabel("Speed Test Logs History", hist_card))
        
        self.history_table = QTableWidget(hist_card)
        self.history_table.setColumnCount(5)
        self.history_table.setHorizontalHeaderLabels(["Date & Time", "Download (Mbps)", "Upload (Mbps)", "Ping (ms)", "Jitter (ms)"])
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history_table.verticalHeader().setVisible(False)
        hc_layout.addWidget(self.history_table)
        
        layout.addWidget(hist_card)

    def load_history(self):
        try:
            history = self.db.get_speed_test_history(limit=25)
            self.history_table.setRowCount(len(history))
            for i, row in enumerate(history):
                date_str = row["Date"].replace("T", " ")[:19]
                self.history_table.setItem(i, 0, QTableWidgetItem(date_str))
                self.history_table.setItem(i, 1, QTableWidgetItem(f"{row['Download']:.2f}"))
                self.history_table.setItem(i, 2, QTableWidgetItem(f"{row['Upload']:.2f}"))
                self.history_table.setItem(i, 3, QTableWidgetItem(f"{row['Ping']:.1f}"))
                self.history_table.setItem(i, 4, QTableWidgetItem(f"{row['Jitter']:.1f}"))
        except Exception as e:
            logger.error(f"Error loading speed test history: {e}")

    @Slot()
    def start_test(self):
        self.test_btn.setEnabled(False)
        self.test_btn.setText("Testing...")
        self.progress_bar.setValue(0)
        
        self.worker = SpeedTestWorker(self)
        self.worker.status_updated.connect(self.on_status_updated)
        self.worker.progress_updated.connect(self.on_progress_updated)
        self.worker.result_ready.connect(self.on_result_ready)
        self.worker.start()

    @Slot(str)
    def on_status_updated(self, msg):
        self.status_lbl.setText(msg)

    @Slot(int)
    def on_progress_updated(self, pct):
        self.progress_bar.setValue(pct)

    @Slot(float, float, float, float)
    def on_result_ready(self, dl, ul, ping, jitter):
        self.test_btn.setEnabled(True)
        self.test_btn.setText("⚡ Start Speed Test")
        
        # Update display values
        self.dl_val.setText(f"{dl:.2f}")
        self.ul_val.setText(f"{ul:.2f}")
        self.ping_val.setText(f"{ping:.1f}")
        self.jitter_lbl.setText(f"Jitter: {jitter:.1f} ms")
        
        # Save to DB if successful
        if dl > 0.0 or ul > 0.0:
            try:
                self.db.log_speed_test(dl, ul, ping, jitter)
                self.load_history()
            except Exception as e:
                logger.error(f"Error logging speed test results: {e}")
                
        # Refresh dashboard metrics
        self.main_win.dashboard_page.update_gateway_info()
