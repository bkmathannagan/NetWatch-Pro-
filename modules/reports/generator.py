import csv
import os
from datetime import datetime
from loguru import logger

# Import reportlab parts. Wrap inside functions or import at top.
# ReportLab is installed in the requirements.txt, we import it.
try:
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
except ImportError:
    logger.warning("ReportLab not fully loaded yet. PDF generation will require packages completed.")

class ReportGenerator:
    def __init__(self, db_manager):
        self.db = db_manager

    def generate_pdf_report(self, output_path):
        """
        Creates a PDF network audit report using ReportLab.
        """
        try:
            doc = SimpleDocTemplate(
                output_path,
                pagesize=letter,
                rightMargin=36,
                leftMargin=36,
                topMargin=36,
                bottomMargin=36
            )
            
            styles = getSampleStyleSheet()
            
            # Custom Styles
            title_style = ParagraphStyle(
                'ReportTitle',
                parent=styles['Heading1'],
                textColor=colors.HexColor('#121212'),
                fontSize=22,
                leading=26,
                spaceAfter=15
            )
            
            section_style = ParagraphStyle(
                'SectionHeader',
                parent=styles['Heading2'],
                textColor=colors.HexColor('#00C853'),
                fontSize=14,
                leading=18,
                spaceBefore=12,
                spaceAfter=6
            )
            
            body_style = ParagraphStyle(
                'ReportBody',
                parent=styles['Normal'],
                textColor=colors.HexColor('#333333'),
                fontSize=9,
                leading=12
            )
            
            table_header_style = ParagraphStyle(
                'TableHeader',
                parent=styles['Normal'],
                textColor=colors.white,
                fontSize=9,
                leading=11,
                fontName='Helvetica-Bold'
            )
            
            table_body_style = ParagraphStyle(
                'TableBody',
                parent=styles['Normal'],
                textColor=colors.HexColor('#333333'),
                fontSize=8,
                leading=10
            )

            story = []
            
            # --- TITLE & METADATA ---
            story.append(Paragraph("NetWatch Pro - Network Audit Report", title_style))
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            story.append(Paragraph(f"<b>Generated On:</b> {now_str}", body_style))
            
            devices = self.db.get_devices()
            online_count = sum(1 for d in devices if d["Status"] == "Online")
            offline_count = len(devices) - online_count
            
            meta_summary = f"<b>Inventory Summary:</b> Total Devices: {len(devices)} | Online: {online_count} | Offline: {offline_count}"
            story.append(Paragraph(meta_summary, body_style))
            story.append(Spacer(1, 15))
            
            # --- DEVICES INVENTORY TABLE ---
            story.append(Paragraph("Devices Discovered", section_style))
            
            # Table headers
            device_data = [[
                Paragraph("<b>IP Address</b>", table_header_style),
                Paragraph("<b>MAC Address</b>", table_header_style),
                Paragraph("<b>Hostname</b>", table_header_style),
                Paragraph("<b>Vendor</b>", table_header_style),
                Paragraph("<b>Type</b>", table_header_style),
                Paragraph("<b>OS</b>", table_header_style),
                Paragraph("<b>Status</b>", table_header_style)
            ]]
            
            for d in devices:
                status_color = "#00C853" if d["Status"] == "Online" else "#F44336"
                device_data.append([
                    Paragraph(d["IP"], table_body_style),
                    Paragraph(d["MAC"] or "N/A", table_body_style),
                    Paragraph(d["Hostname"] or "N/A", table_body_style),
                    Paragraph(d["Vendor"] or "Unknown", table_body_style),
                    Paragraph(d["Type"] or "N/A", table_body_style),
                    Paragraph(d["OS"] or "N/A", table_body_style),
                    Paragraph(f"<font color='{status_color}'><b>{d['Status']}</b></font>", table_body_style)
                ])
                
            # Render Table (Widths matching letter page printable width = 612 - 72 = 540)
            dev_table = Table(device_data, colWidths=[75, 100, 100, 95, 60, 60, 50])
            dev_table.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E1E1E')),
                ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CCCCCC')),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F9F9F9')]),
                ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                ('TOPPADDING', (0,0), (-1,-1), 5),
            ]))
            
            story.append(dev_table)
            story.append(Spacer(1, 15))
            
            # --- PORT SCANS SUMMARY ---
            story.append(Paragraph("Security Audit - Open Ports", section_style))
            
            port_data = [[
                Paragraph("<b>Device IP</b>", table_header_style),
                Paragraph("<b>Port</b>", table_header_style),
                Paragraph("<b>Service</b>", table_header_style),
                Paragraph("<b>State</b>", table_header_style),
                Paragraph("<b>Version</b>", table_header_style),
                Paragraph("<b>Risk Level</b>", table_header_style)
            ]]
            
            port_count = 0
            for d in devices:
                ports = self.db.get_ports(d["DeviceID"])
                for p in ports:
                    if p["State"] == "Open":
                        port_count += 1
                        risk_color = "#F44336" if p["RiskLevel"] == "Critical" else ("#FFC107" if p["RiskLevel"] == "Medium" else "#00C853")
                        port_data.append([
                            Paragraph(d["IP"], table_body_style),
                            Paragraph(f"{p['Port']}/{p['Protocol']}", table_body_style),
                            Paragraph(p["Service"], table_body_style),
                            Paragraph(p["State"], table_body_style),
                            Paragraph(p["Version"] or "N/A", table_body_style),
                            Paragraph(f"<font color='{risk_color}'><b>{p['RiskLevel']}</b></font>", table_body_style)
                        ])
            
            if port_count > 0:
                port_table = Table(port_data, colWidths=[90, 60, 90, 60, 160, 80])
                port_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E1E1E')),
                    ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CCCCCC')),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F9F9F9')]),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                    ('TOPPADDING', (0,0), (-1,-1), 5),
                ]))
                story.append(port_table)
            else:
                story.append(Paragraph("No open ports found on scanned devices.", body_style))
                
            story.append(Spacer(1, 15))
            
            # --- ALERTS AUDIT ---
            story.append(Paragraph("Recent Security & Connection Alerts", section_style))
            alerts = self.db.get_alerts(limit=30, show_resolved=True)
            
            alert_data = [[
                Paragraph("<b>Timestamp</b>", table_header_style),
                Paragraph("<b>Device ID</b>", table_header_style),
                Paragraph("<b>Alert Type</b>", table_header_style),
                Paragraph("<b>Description</b>", table_header_style)
            ]]
            
            for a in alerts:
                alert_data.append([
                    Paragraph(a["DateTime"].replace("T", " ")[:19], table_body_style),
                    Paragraph(a["DeviceID"], table_body_style),
                    Paragraph(a["AlertType"], table_body_style),
                    Paragraph(a["Description"], table_body_style)
                ])
                
            if len(alerts) > 0:
                alert_table = Table(alert_data, colWidths=[110, 110, 90, 230])
                alert_table.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#1E1E1E')),
                    ('ALIGN', (0,0), (-1,-1), 'LEFT'),
                    ('VALIGN', (0,0), (-1,-1), 'TOP'),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor('#CCCCCC')),
                    ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#F9F9F9')]),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 5),
                    ('TOPPADDING', (0,0), (-1,-1), 5),
                ]))
                story.append(alert_table)
            else:
                story.append(Paragraph("No alerts recorded.", body_style))

            # Build PDF
            doc.build(story)
            logger.info(f"PDF report successfully created at: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error generating PDF report: {e}")
            return False

    def generate_csv_report(self, output_path):
        """
        Exports device list to a CSV spreadsheet.
        """
        try:
            devices = self.db.get_devices()
            with open(output_path, mode='w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                # Write header
                writer.writerow(["DeviceID", "IP Address", "MAC Address", "Hostname", "Vendor", "Type", "OS", "Status", "First Seen", "Last Seen", "Notes", "Location"])
                
                # Write devices
                for d in devices:
                    writer.writerow([
                        d["DeviceID"],
                        d["IP"],
                        d["MAC"] or "",
                        d["Hostname"] or "",
                        d["Vendor"] or "",
                        d["Type"] or "",
                        d["OS"] or "",
                        d["Status"],
                        d["FirstSeen"],
                        d["LastSeen"],
                        d["Notes"] or "",
                        d["Location"] or ""
                    ])
            logger.info(f"CSV report exported to: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error exporting CSV: {e}")
            return False

    def generate_html_report(self, output_path):
        """
        Exports an interactive HTML overview dashboard report.
        """
        try:
            devices = self.db.get_devices()
            online_count = sum(1 for d in devices if d["Status"] == "Online")
            offline_count = len(devices) - online_count
            
            html_rows = ""
            for d in devices:
                status_badge = f"<span class='badge {"bg-success" if d["Status"] == "Online" else "bg-danger"}'>{d["Status"]}</span>"
                html_rows += f"""
                <tr>
                    <td>{d["IP"]}</td>
                    <td>{d["MAC"] or "N/A"}</td>
                    <td>{d["Hostname"] or "N/A"}</td>
                    <td>{d["Vendor"] or "Unknown"}</td>
                    <td>{d["Type"] or "N/A"}</td>
                    <td>{d["OS"] or "N/A"}</td>
                    <td>{status_badge}</td>
                </tr>
                """
                
            html_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>NetWatch Pro - Network Report</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
        body {{ background-color: #f8f9fa; font-family: sans-serif; padding-top: 20px; }}
        .card {{ margin-bottom: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }}
        .table-container {{ background-color: #fff; border-radius: 8px; padding: 20px; box-shadow: 0 4px 6px rgba(0,0,0,0.05); }}
    </style>
</head>
<body>
    <div class="container">
        <div class="row align-items-center mb-4">
            <div class="col">
                <h1 class="text-dark">NetWatch Pro</h1>
                <p class="text-secondary">Network Inventory Audit Report</p>
            </div>
            <div class="col-auto text-end">
                <span class="text-muted">Generated On: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</span>
            </div>
        </div>

        <div class="row text-center">
            <div class="col-md-4">
                <div class="card bg-primary text-white">
                    <div class="card-body">
                        <h3>{len(devices)}</h3>
                        <p class="mb-0">Total Devices</p>
                    </div>
                </div>
            </div>
            <div class="col-md-4">
                <div class="card bg-success text-white">
                    <div class="card-body">
                        <h3>{online_count}</h3>
                        <p class="mb-0">Online Devices</p>
                    </div>
                </div>
            </div>
            <div class="col-md-4">
                <div class="card bg-danger text-white">
                    <div class="card-body">
                        <h3>{offline_count}</h3>
                        <p class="mb-0">Offline Devices</p>
                    </div>
                </div>
            </div>
        </div>

        <div class="table-container mt-4">
            <h3 class="mb-3">Discovered Devices</h3>
            <table class="table table-hover align-middle">
                <thead class="table-dark">
                    <tr>
                        <th>IP Address</th>
                        <th>MAC Address</th>
                        <th>Hostname</th>
                        <th>Vendor</th>
                        <th>Device Type</th>
                        <th>OS</th>
                        <th>Status</th>
                    </tr>
                </thead>
                <tbody>
                    {html_rows}
                </tbody>
            </table>
        </div>
    </div>
</body>
</html>
"""
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_content)
            logger.info(f"HTML report successfully created at: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error generating HTML report: {e}")
            return False
