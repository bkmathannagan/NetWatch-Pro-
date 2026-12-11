import urllib.request
import json
import smtplib
from email.mime.text import MIMEText
import threading
from loguru import logger

class AlertNotifier:
    @staticmethod
    def send_notifications_async(db_manager, alert_type, description):
        """
        Loads active settings and fires webhooks / email in a separate worker thread.
        """
        t = threading.Thread(
            target=AlertNotifier._dispatch_all, 
            args=(db_manager, alert_type, description), 
            daemon=True
        )
        t.start()

    @staticmethod
    def _dispatch_all(db_manager, alert_type, description):
        try:
            settings = db_manager.get_webhook_settings()
            if not settings:
                return

            # 1. Dispatch Discord Webhook
            discord_url = settings.get("DiscordWebhook", "").strip()
            if discord_url:
                AlertNotifier._send_discord(discord_url, alert_type, description)

            # 2. Dispatch Slack Webhook
            slack_url = settings.get("SlackWebhook", "").strip()
            if slack_url:
                AlertNotifier._send_slack(slack_url, alert_type, description)

            # 3. Dispatch SMTP Email
            smtp_server = settings.get("SMTPServer", "").strip()
            recipient = settings.get("RecipientEmail", "").strip()
            if smtp_server and recipient:
                AlertNotifier._send_email(settings, alert_type, description)

        except Exception as e:
            logger.error(f"Error in alert notification worker: {e}")

    @staticmethod
    def _send_discord(url, alert_type, description):
        payload = {
            "embeds": [{
                "title": f"🚨 NetWatch Pro Alert: {alert_type}",
                "description": description,
                "color": 16711680 # Red
            }]
        }
        try:
            req = urllib.request.Request(
                url, 
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'}
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                logger.info(f"Discord Webhook dispatched alert. Response code: {resp.status}")
        except Exception as e:
            logger.error(f"Failed to dispatch Discord Webhook: {e}")

    @staticmethod
    def _send_slack(url, alert_type, description):
        payload = {
            "text": f"🚨 *NetWatch Pro Alert: {alert_type}*\n>{description}"
        }
        try:
            req = urllib.request.Request(
                url, 
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'}
            )
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                logger.info(f"Slack Webhook dispatched alert. Response code: {resp.status}")
        except Exception as e:
            logger.error(f"Failed to dispatch Slack Webhook: {e}")

    @staticmethod
    def _send_email(settings, alert_type, description):
        try:
            smtp_server = settings.get("SMTPServer")
            smtp_port = int(settings.get("SMTPPort", 587))
            smtp_user = settings.get("SMTPUser")
            smtp_pass = settings.get("SMTPPass")
            recipient = settings.get("RecipientEmail")

            if not smtp_user or not smtp_pass:
                logger.debug("SMTP user or password missing. Skipping email notification.")
                return

            msg = MIMEText(f"NetWatch Pro Alert Incident Log:\n\nType: {alert_type}\nTimestamp: Auto\n\nDetails:\n{description}")
            msg['Subject'] = f"🚨 [NetWatch Pro Alert] - {alert_type}"
            msg['From'] = smtp_user
            msg['To'] = recipient

            # Standard SMTP connect & starttls
            with smtplib.SMTP(smtp_server, smtp_port, timeout=3.0) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
                logger.info(f"Alert email sent successfully to {recipient}")
        except Exception as e:
            logger.error(f"Failed to send email alert: {e}")
