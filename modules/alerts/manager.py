from loguru import logger
from datetime import datetime

try:
    from plyer import notification
    PLYER_AVAILABLE = True
except ImportError:
    logger.warning("Plyer not available yet. Notification will fall back to logging.")
    PLYER_AVAILABLE = False

class AlertManager:
    def __init__(self, db_manager):
        self.db = db_manager
        self.desktop_notifications_enabled = True

    def toggle_desktop_notifications(self, enabled):
        self.desktop_notifications_enabled = enabled
        logger.info(f"Desktop notifications set to: {enabled}")

    def trigger_alert(self, device_id, alert_type, description):
        """
        Main entry point to dispatch alerts.
        Logs to Database and triggers a OS desktop notification balloon.
        """
        # 1. Log to DB
        try:
            self.db.log_alert(device_id, alert_type, description)
            logger.info(f"[ALERT:{alert_type}] Device: {device_id} - {description}")
        except Exception as e:
            logger.error(f"Failed to log alert to database: {e}")

        # 2. Trigger OS Desktop Notification (if enabled)
        if self.desktop_notifications_enabled and PLYER_AVAILABLE:
            try:
                # Set custom icons or title depending on severity
                title = f"NetWatch Pro: {alert_type}"
                
                # Truncate description if too long
                msg = description
                if len(msg) > 256:
                    msg = msg[:253] + "..."
                    
                notification.notify(
                    title=title,
                    message=msg,
                    app_name="NetWatch Pro",
                    app_icon=None, # In future, we can point to a standard icon file (.ico)
                    timeout=5      # Duration in seconds
                )
            except Exception as notify_err:
                logger.error(f"Failed to display desktop notification: {notify_err}")
