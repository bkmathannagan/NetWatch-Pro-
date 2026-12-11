import sqlite3
import os
import hashlib
from datetime import datetime
from loguru import logger

class DBManager:
    def __init__(self, db_path="database/netwatch.db"):
        self.db_path = db_path
        # Ensure database directory exists
        db_dir = os.path.dirname(self.db_path)
        if db_dir and not os.path.exists(db_dir):
            os.makedirs(db_dir, exist_ok=True)
        
        self.init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        # Enable WAL mode for concurrent reading/writing
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Devices table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS Devices (
                DeviceID TEXT PRIMARY KEY,
                IP TEXT NOT NULL,
                MAC TEXT,
                Vendor TEXT,
                Hostname TEXT,
                OS TEXT,
                Type TEXT,
                FirstSeen TEXT,
                LastSeen TEXT,
                Status TEXT,
                Notes TEXT,
                IsFavorite INTEGER DEFAULT 0,
                Location TEXT
            )
            """)

            # PingHistory table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS PingHistory (
                HistoryID INTEGER PRIMARY KEY AUTOINCREMENT,
                DeviceID TEXT,
                Time TEXT,
                Latency REAL,
                PacketLoss REAL,
                FOREIGN KEY(DeviceID) REFERENCES Devices(DeviceID) ON DELETE CASCADE
            )
            """)

            # PortScan table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS PortScan (
                ScanID INTEGER PRIMARY KEY AUTOINCREMENT,
                DeviceID TEXT,
                Port INTEGER,
                Protocol TEXT,
                Service TEXT,
                State TEXT,
                Version TEXT,
                RiskLevel TEXT,
                FOREIGN KEY(DeviceID) REFERENCES Devices(DeviceID) ON DELETE CASCADE,
                UNIQUE(DeviceID, Port, Protocol)
            )
            """)

            # Alerts table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS Alerts (
                AlertID INTEGER PRIMARY KEY AUTOINCREMENT,
                DeviceID TEXT,
                AlertType TEXT,
                Description TEXT,
                DateTime TEXT,
                IsResolved INTEGER DEFAULT 0,
                FOREIGN KEY(DeviceID) REFERENCES Devices(DeviceID) ON DELETE CASCADE
            )
            """)

            # SpeedTests table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS SpeedTests (
                SpeedID INTEGER PRIMARY KEY AUTOINCREMENT,
                Download REAL,
                Upload REAL,
                Ping REAL,
                Jitter REAL,
                Date TEXT
            )
            """)

            # BandwidthUsage table
            # Create Users table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS Users (
                UserID INTEGER PRIMARY KEY AUTOINCREMENT,
                Username TEXT UNIQUE NOT NULL,
                PasswordHash TEXT NOT NULL,
                Role TEXT NOT NULL
            )
            """)

            # Schema Migration: Add Subnet column to Devices
            try:
                cursor.execute("ALTER TABLE Devices ADD COLUMN Subnet TEXT;")
            except sqlite3.OperationalError:
                # Column already exists
                pass

            # Schema Migration: Add IsWhitelisted and Layout coordinates to Devices
            try:
                cursor.execute("ALTER TABLE Devices ADD COLUMN IsWhitelisted INTEGER DEFAULT 0;")
            except sqlite3.OperationalError:
                pass
            try:
                cursor.execute("ALTER TABLE Devices ADD COLUMN LayoutX REAL;")
            except sqlite3.OperationalError:
                pass
            try:
                cursor.execute("ALTER TABLE Devices ADD COLUMN LayoutY REAL;")
            except sqlite3.OperationalError:
                pass
            # Create People Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS People (
                PersonID INTEGER PRIMARY KEY AUTOINCREMENT,
                Name TEXT UNIQUE NOT NULL,
                Role TEXT
            )
            """)

            # Create PersonDevices Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS PersonDevices (
                PersonID INTEGER,
                DeviceID TEXT UNIQUE,
                FOREIGN KEY(PersonID) REFERENCES People(PersonID) ON DELETE CASCADE,
                FOREIGN KEY(DeviceID) REFERENCES Devices(DeviceID) ON DELETE CASCADE
            )
            """)

            # Create PresenceLog Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS PresenceLog (
                LogID INTEGER PRIMARY KEY AUTOINCREMENT,
                DeviceID TEXT,
                Time TEXT,
                Event TEXT,
                FOREIGN KEY(DeviceID) REFERENCES Devices(DeviceID) ON DELETE CASCADE
            )
            """)

            try:
                cursor.execute("ALTER TABLE Devices ADD COLUMN InternetBlocked INTEGER DEFAULT 0;")
            except sqlite3.OperationalError:
                pass

            try:
                cursor.execute("ALTER TABLE Devices ADD COLUMN DownloadRate REAL DEFAULT 0.0;")
            except sqlite3.OperationalError:
                pass

            try:
                cursor.execute("ALTER TABLE Devices ADD COLUMN UploadRate REAL DEFAULT 0.0;")
            except sqlite3.OperationalError:
                pass

            # Create PortHistory Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS PortHistory (
                HistoryID INTEGER PRIMARY KEY AUTOINCREMENT,
                DeviceID TEXT,
                Port INTEGER,
                Protocol TEXT,
                Service TEXT,
                OldState TEXT,
                NewState TEXT,
                Timestamp TEXT
            )
            """)

            # Create WebhookSettings Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS WebhookSettings (
                SettingID INTEGER PRIMARY KEY AUTOINCREMENT,
                DiscordWebhook TEXT,
                SlackWebhook TEXT,
                SMTPServer TEXT,
                SMTPPort INTEGER,
                SMTPUser TEXT,
                SMTPPass TEXT,
                RecipientEmail TEXT
            )
            """)

            # Seed default WebhookSettings row if none exists
            cursor.execute("SELECT COUNT(*) as cnt FROM WebhookSettings")
            if cursor.fetchone()["cnt"] == 0:
                cursor.execute("""
                INSERT INTO WebhookSettings (DiscordWebhook, SlackWebhook, SMTPServer, SMTPPort, SMTPUser, SMTPPass, RecipientEmail)
                VALUES ('', '', 'smtp.gmail.com', 587, '', '', '')
                """)

            conn.commit()
            logger.info("Database schemas initialized successfully in WAL mode.")

    # --- DEVICE OPERATIONS ---

    def save_device(self, device_data):
        """
        Inserts or updates a device in the database.
        device_data should be a dict with: DeviceID, IP, MAC, Vendor, Hostname, OS, Type, Status, etc.
        """
        device_id = device_data.get("DeviceID") or device_data.get("MAC") or device_data.get("IP")
        if not device_id:
            logger.error("Cannot save device without DeviceID, MAC or IP")
            return None
        
        now_str = datetime.now().isoformat()
        
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Check if device already exists
            cursor.execute("SELECT FirstSeen, Notes, IsFavorite, Location FROM Devices WHERE DeviceID = ?", (device_id,))
            row = cursor.fetchone()
            
            if row:
                first_seen = row["FirstSeen"]
                notes = row["Notes"]
                is_favorite = row["IsFavorite"]
                location = row["Location"]
                
                # Update details but preserve user-configured settings (notes, favorite, location, first_seen)
                cursor.execute("""
                UPDATE Devices SET 
                    IP = ?,
                    MAC = ?,
                    Vendor = COALESCE(?, Vendor),
                    Hostname = COALESCE(?, Hostname),
                    OS = COALESCE(?, OS),
                    Type = COALESCE(?, Type),
                    LastSeen = ?,
                    Status = ?,
                    Subnet = COALESCE(?, Subnet),
                    IsWhitelisted = COALESCE(?, IsWhitelisted),
                    LayoutX = COALESCE(?, LayoutX),
                    LayoutY = COALESCE(?, LayoutY),
                    InternetBlocked = COALESCE(?, InternetBlocked),
                    DownloadRate = COALESCE(?, DownloadRate),
                    UploadRate = COALESCE(?, UploadRate)
                WHERE DeviceID = ?
                """, (
                    device_data.get("IP"),
                    device_data.get("MAC"),
                    device_data.get("Vendor"),
                    device_data.get("Hostname"),
                    device_data.get("OS"),
                    device_data.get("Type"),
                    now_str,
                    device_data.get("Status", "Online"),
                    device_data.get("Subnet"),
                    device_data.get("IsWhitelisted"),
                    device_data.get("LayoutX"),
                    device_data.get("LayoutY"),
                    device_data.get("InternetBlocked"),
                    device_data.get("DownloadRate"),
                    device_data.get("UploadRate"),
                    device_id
                ))
            else:
                first_seen = now_str
                notes = device_data.get("Notes", "")
                is_favorite = device_data.get("IsFavorite", 0)
                location = device_data.get("Location", "")
                subnet = device_data.get("Subnet", "")
                
                cursor.execute("""
                INSERT INTO Devices (DeviceID, IP, MAC, Vendor, Hostname, OS, Type, FirstSeen, LastSeen, Status, Notes, IsFavorite, Location, Subnet, IsWhitelisted, LayoutX, LayoutY, InternetBlocked, DownloadRate, UploadRate)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    device_id,
                    device_data.get("IP"),
                    device_data.get("MAC"),
                    device_data.get("Vendor"),
                    device_data.get("Hostname"),
                    device_data.get("OS"),
                    device_data.get("Type"),
                    first_seen,
                    now_str,
                    device_data.get("Status", "Online"),
                    notes,
                    is_favorite,
                    location,
                    subnet,
                    device_data.get("IsWhitelisted", 0),
                    device_data.get("LayoutX"),
                    device_data.get("LayoutY"),
                    device_data.get("InternetBlocked", 0),
                    device_data.get("DownloadRate", 0.0),
                    device_data.get("UploadRate", 0.0)
                ))
            conn.commit()
            return device_id

    def update_device_notes(self, device_id, notes, location=None, is_favorite=None):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if location is not None and is_favorite is not None:
                cursor.execute("UPDATE Devices SET Notes = ?, Location = ?, IsFavorite = ? WHERE DeviceID = ?", (notes, location, is_favorite, device_id))
            elif location is not None:
                cursor.execute("UPDATE Devices SET Notes = ?, Location = ? WHERE DeviceID = ?", (notes, location, device_id))
            elif is_favorite is not None:
                cursor.execute("UPDATE Devices SET Notes = ?, IsFavorite = ? WHERE DeviceID = ?", (notes, is_favorite, device_id))
            else:
                cursor.execute("UPDATE Devices SET Notes = ? WHERE DeviceID = ?", (notes, device_id))
            conn.commit()

    def get_devices(self, filter_status=None, filter_type=None, search_query=None, filter_subnet=None):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            query = "SELECT * FROM Devices WHERE 1=1"
            params = []
            
            if filter_status:
                query += " AND Status = ?"
                params.append(filter_status)
            if filter_type:
                query += " AND Type = ?"
                params.append(filter_type)
            if filter_subnet:
                query += " AND Subnet = ?"
                params.append(filter_subnet)
            if search_query:
                query += " AND (IP LIKE ? OR MAC LIKE ? OR Hostname LIKE ? OR Vendor LIKE ? OR OS LIKE ? OR Notes LIKE ?)"
                like_q = f"%{search_query}%"
                params.extend([like_q] * 6)
                
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    # --- USER AUTHENTICATION & SUBNET QUERIES ---

    def hash_password(self, password):
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def add_user(self, username, password, role):
        hashed = self.hash_password(password)
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                INSERT INTO Users (Username, PasswordHash, Role)
                VALUES (?, ?, ?)
                """, (username, hashed, role))
                conn.commit()
                logger.info(f"User {username} successfully registered with role {role}.")
                return True
        except sqlite3.IntegrityError:
            logger.error(f"Failed to register user {username}: Username already exists.")
            return False

    def verify_user(self, username, password):
        hashed = self.hash_password(password)
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM Users WHERE Username = ? AND PasswordHash = ?", (username, hashed))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_user_count(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM Users")
            return cursor.fetchone()[0]

    def get_subnets(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT Subnet FROM Devices WHERE Subnet IS NOT NULL AND Subnet != ''")
            return [row["Subnet"] for row in cursor.fetchall()]

    def update_device_layout(self, device_id, x, y):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE Devices SET LayoutX = ?, LayoutY = ? WHERE DeviceID = ?", (x, y, device_id))
            conn.commit()

    def toggle_device_whitelist(self, device_id, is_whitelisted):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE Devices SET IsWhitelisted = ? WHERE DeviceID = ?", (1 if is_whitelisted else 0, device_id))
            conn.commit()

    def toggle_device_internet(self, device_id, is_blocked):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE Devices SET InternetBlocked = ? WHERE DeviceID = ?", (1 if is_blocked else 0, device_id))
            conn.commit()

    def clear_device_layouts(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE Devices SET LayoutX = NULL, LayoutY = NULL")
            conn.commit()

    # --- PEOPLE & PRESENCE OPERATIONS ---

    def add_person(self, name, role="Family"):
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO People (Name, Role) VALUES (?, ?)", (name, role))
                conn.commit()
                return cursor.lastrowid
        except sqlite3.IntegrityError:
            return None

    def get_people(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM People")
            return [dict(row) for row in cursor.fetchall()]

    def delete_person(self, person_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM People WHERE PersonID = ?", (person_id,))
            conn.commit()

    def link_device_to_person(self, person_id, device_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM PersonDevices WHERE DeviceID = ?", (device_id,))
            if person_id is not None:
                cursor.execute("INSERT INTO PersonDevices (PersonID, DeviceID) VALUES (?, ?)", (person_id, device_id))
            conn.commit()

    def get_person_devices(self, person_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT Devices.* FROM Devices
            JOIN PersonDevices ON Devices.DeviceID = PersonDevices.DeviceID
            WHERE PersonDevices.PersonID = ?
            """, (person_id,))
            return [dict(row) for row in cursor.fetchall()]

    def get_device_person(self, device_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT People.* FROM People
            JOIN PersonDevices ON People.PersonID = PersonDevices.PersonID
            WHERE PersonDevices.DeviceID = ?
            """, (device_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def log_presence(self, device_id, event):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO PresenceLog (DeviceID, Time, Event)
            VALUES (?, ?, ?)
            """, (device_id, datetime.now().isoformat(), event))
            conn.commit()

    def get_presence_logs(self, limit=100):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT PresenceLog.*, Devices.Hostname, Devices.IP, People.Name AS PersonName FROM PresenceLog
            LEFT JOIN Devices ON PresenceLog.DeviceID = Devices.DeviceID
            LEFT JOIN PersonDevices ON Devices.DeviceID = PersonDevices.DeviceID
            LEFT JOIN People ON PersonDevices.PersonID = People.PersonID
            ORDER BY LogID DESC LIMIT ?
            """, (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def get_device(self, device_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM Devices WHERE DeviceID = ?", (device_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def set_all_devices_offline(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE Devices SET Status = 'Offline'")
            conn.commit()

    # --- PING HISTORY OPERATIONS ---

    def log_ping(self, device_id, latency, packet_loss=0.0):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO PingHistory (DeviceID, Time, Latency, PacketLoss)
            VALUES (?, ?, ?, ?)
            """, (device_id, datetime.now().isoformat(), latency, packet_loss))
            conn.commit()

    def get_ping_history(self, device_id, limit=50):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT * FROM PingHistory 
            WHERE DeviceID = ? 
            ORDER BY Time DESC 
            LIMIT ?
            """, (device_id, limit))
            # Return list in chronological order
            rows = cursor.fetchall()
            return [dict(row) for row in reversed(rows)]

    # --- PORT SCAN OPERATIONS ---

    def save_port_scan_result(self, device_id, port, protocol, service, state, version="", risk_level="Low"):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT OR REPLACE INTO PortScan (DeviceID, Port, Protocol, Service, State, Version, RiskLevel)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (device_id, port, protocol, service, state, version, risk_level))
            conn.commit()

    def get_ports(self, device_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM PortScan WHERE DeviceID = ? ORDER BY Port ASC", (device_id,))
            return [dict(row) for row in cursor.fetchall()]

    def clear_ports(self, device_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM PortScan WHERE DeviceID = ?", (device_id,))
            conn.commit()

    # --- ALERTS OPERATIONS ---

    def log_alert(self, device_id, alert_type, description):
        now_str = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO Alerts (DeviceID, AlertType, Description, DateTime, IsResolved)
            VALUES (?, ?, ?, ?, 0)
            """, (device_id, alert_type, description, now_str))
            conn.commit()
            
        try:
            from modules.alerts.alert_notifier import AlertNotifier
            AlertNotifier.send_notifications_async(self, alert_type, description)
        except Exception as e:
            logger.error(f"Error triggering alert notification dispatcher: {e}")

    def get_alerts(self, limit=100, show_resolved=False):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if show_resolved:
                cursor.execute("SELECT * FROM Alerts ORDER BY DateTime DESC LIMIT ?", (limit,))
            else:
                cursor.execute("SELECT * FROM Alerts WHERE IsResolved = 0 ORDER BY DateTime DESC LIMIT ?", (limit,))
            return [dict(row) for row in cursor.fetchall()]

    def resolve_alert(self, alert_id):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE Alerts SET IsResolved = 1 WHERE AlertID = ?", (alert_id,))
            conn.commit()

    # --- SPEED TEST OPERATIONS ---

    def log_speed_test(self, download, upload, ping, jitter):
        now_str = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO SpeedTests (Download, Upload, Ping, Jitter, Date)
            VALUES (?, ?, ?, ?, ?)
            """, (download, upload, ping, jitter, now_str))
            conn.commit()

    def get_speed_test_history(self, limit=50):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM SpeedTests ORDER BY Date DESC LIMIT ?", (limit,))
            return [dict(row) for row in cursor.fetchall()]

    # --- BANDWIDTH MONITOR OPERATIONS ---

    def log_bandwidth(self, download_bytes, upload_bytes):
        date_str = datetime.now().strftime("%Y-%m-%d")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # Accumulate bandwidth bytes if date exists, else insert
            cursor.execute("""
            INSERT INTO BandwidthUsage (Date, DownloadBytes, UploadBytes)
            VALUES (?, ?, ?)
            ON CONFLICT(Date) DO UPDATE SET
                DownloadBytes = DownloadBytes + excluded.DownloadBytes,
                UploadBytes = UploadBytes + excluded.UploadBytes
            """, (date_str, download_bytes, upload_bytes))
            conn.commit()

    def get_bandwidth_history(self, limit=30):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM BandwidthUsage ORDER BY Date DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
            return [dict(row) for row in reversed(rows)]

    # --- WEBHOOK & TRAFFIC OPERATIONS ---

    def get_webhook_settings(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM WebhookSettings LIMIT 1")
            row = cursor.fetchone()
            return dict(row) if row else None

    def save_webhook_settings(self, settings):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            UPDATE WebhookSettings SET
                DiscordWebhook = ?,
                SlackWebhook = ?,
                SMTPServer = ?,
                SMTPPort = ?,
                SMTPUser = ?,
                SMTPPass = ?,
                RecipientEmail = ?
            WHERE SettingID = 1
            """, (
                settings.get("DiscordWebhook", ""),
                settings.get("SlackWebhook", ""),
                settings.get("SMTPServer", "smtp.gmail.com"),
                int(settings.get("SMTPPort", 587)),
                settings.get("SMTPUser", ""),
                settings.get("SMTPPass", ""),
                settings.get("RecipientEmail", "")
            ))
            conn.commit()

    def update_device_bandwidth_rates(self, device_id, download_rate, upload_rate):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE Devices SET DownloadRate = ?, UploadRate = ? WHERE DeviceID = ?", (download_rate, upload_rate, device_id))
            conn.commit()

    def log_port_history(self, device_id, port, protocol, service, old_state, new_state):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO PortHistory (DeviceID, Port, Protocol, Service, OldState, NewState, Timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (device_id, port, protocol, service, old_state, new_state, datetime.now().isoformat()))
            conn.commit()

    def get_port_history(self, limit=50):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT PortHistory.*, Devices.Hostname, Devices.IP FROM PortHistory
            LEFT JOIN Devices ON PortHistory.DeviceID = Devices.DeviceID
            ORDER BY HistoryID DESC LIMIT ?
            """, (limit,))
            return [dict(row) for row in cursor.fetchall()]
