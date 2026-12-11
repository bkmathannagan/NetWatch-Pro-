import time
from PySide6.QtCore import QThread, Signal
from loguru import logger
import psutil

class SystemMonitor(QThread):
    # Signals for UI updates
    metrics_updated = Signal(float, float, float, float)  # cpu_%, ram_%, download_bytes_sec, upload_bytes_sec

    def __init__(self, db_manager, interval_seconds=1.0):
        super().__init__()
        self.db = db_manager
        self.interval = interval_seconds
        self.running = True
        
        # Initialize net I/O counters
        try:
            self.last_io = psutil.net_io_counters()
        except Exception as e:
            logger.warning(f"Failed to initialize net I/O counters: {e}")
            self.last_io = None

    def run(self):
        logger.info("SystemMonitor background worker started.")
        save_counter = 0
        accumulated_recv = 0
        accumulated_sent = 0
        
        while self.running:
            try:
                # 1. Get CPU and RAM metrics
                cpu = psutil.cpu_percent()
                ram = psutil.virtual_memory().percent
                
                # 2. Get network speeds
                dl_speed = 0.0
                ul_speed = 0.0
                
                if self.last_io:
                    try:
                        current_io = psutil.net_io_counters()
                        bytes_recv = current_io.bytes_recv - self.last_io.bytes_recv
                        bytes_sent = current_io.bytes_sent - self.last_io.bytes_sent
                        
                        # Store current I/O for next loop
                        self.last_io = current_io
                        
                        # Speed is bytes over the interval
                        dl_speed = bytes_recv / self.interval
                        ul_speed = bytes_sent / self.interval
                        
                        # Accumulate for DB logging
                        accumulated_recv += bytes_recv
                        accumulated_sent += bytes_sent
                    except Exception as io_err:
                        logger.error(f"Error reading net I/O speed: {io_err}")
                else:
                    # Retry initializing I/O counters if initially failed
                    try:
                        self.last_io = psutil.net_io_counters()
                    except Exception:
                        pass
                
                # Emit metrics to UI
                self.metrics_updated.emit(cpu, ram, dl_speed, ul_speed)
                
                # Write to database every 10 seconds to avoid database churn
                save_counter += 1
                if save_counter >= 10:
                    if accumulated_recv > 0 or accumulated_sent > 0:
                        self.db.log_bandwidth(accumulated_recv, accumulated_sent)
                        accumulated_recv = 0
                        accumulated_sent = 0
                    save_counter = 0
                    
            except Exception as e:
                logger.error(f"SystemMonitor error: {e}")
                
            time.sleep(self.interval)
            
        # Save any remaining accumulated traffic before exit
        if accumulated_recv > 0 or accumulated_sent > 0:
            try:
                self.db.log_bandwidth(accumulated_recv, accumulated_sent)
            except Exception as e:
                logger.error(f"Failed to save final bandwidth bytes: {e}")
                
        logger.info("SystemMonitor background worker stopped.")

    def stop(self):
        self.running = False
        self.wait()
