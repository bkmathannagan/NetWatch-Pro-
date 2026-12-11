import math
import os
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QGraphicsView, QGraphicsScene, QGraphicsEllipseItem, QGraphicsSimpleTextItem, QGraphicsItem, QDialog,
    QFileDialog, QMessageBox
)
from PySide6.QtGui import QPen, QBrush, QColor, QPainter, QPixmap
from PySide6.QtCore import Qt, SLOT, Slot
from loguru import logger

from ui.widgets.device_detail_dialog import DeviceDetailDialog

def get_device_emoji(dev_type):
    emojis = {
        "Desktop": "💻", "Laptop": "💻", "Printer": "🖨️", "Router": "🌐",
        "Switch": "🖧", "Access Point": "📶", "NAS": "🗄️", "Android": "📱",
        "iPhone": "📱", "Camera": "📷", "Smart TV": "📺", "Gaming Console": "🎮",
        "IoT": "🔌", "Server": "🖥️", "Linux Server": "🖥️", "Windows Server": "🖥️"
    }
    return emojis.get(dev_type, "❓")

class LinkItem(QGraphicsItem):
    """
    Drawn connection link line between two device nodes.
    """
    def __init__(self, node_a, node_b):
        super().__init__()
        self.node_a = node_a
        self.node_b = node_b
        node_a.links.append(self)
        node_b.links.append(self)
        
        # Draw under nodes
        self.setZValue(-1)
        self.pen = QPen(QColor("#00B0FF"), 1.5, Qt.DashLine)

    def boundingRect(self):
        p1 = self.node_a.pos()
        p2 = self.node_b.pos()
        return QGraphicsEllipseItem(
            min(p1.x(), p2.x()), min(p1.y(), p2.y()),
            abs(p1.x() - p2.x()) + 10, abs(p1.y() - p2.y()) + 10
        ).rect()

    def paint(self, painter, option, widget=None):
        p1 = self.node_a.pos()
        p2 = self.node_b.pos()
        painter.setPen(self.pen)
        painter.drawLine(p1, p2)

    def update_position(self):
        self.prepareGeometryChange()
        self.update()

class DeviceNodeItem(QGraphicsEllipseItem):
    """
    Draggable circular node representing a network device.
    """
    def __init__(self, device, x, y, size=60):
        super().__init__(-size/2, -size/2, size, size)
        self.device = device
        self.device_id = device["DeviceID"]
        self.links = []
        
        # Enable dragging & geometry notifications
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        
        # Color coding on status
        status = device.get("Status", "Offline")
        brush_color = QColor("#00C853") if status == "Online" else QColor("#F44336")
        
        # Glowing border style
        self.setBrush(QBrush(brush_color))
        self.setPen(QPen(QColor("#FFFFFF"), 2.5))
        
        # Add emoji text inside circle
        emoji = get_device_emoji(device.get("Type"))
        self.emoji_item = QGraphicsSimpleTextItem(emoji, self)
        self.emoji_item.setBrush(QBrush(QColor("#FFFFFF")))
        # Center the emoji
        self.emoji_item.setPos(-10, -11)
        
        # Add hostname / IP text label below node
        label_text = device.get("Hostname") or device.get("IP", "Device")
        if len(label_text) > 16:
            label_text = label_text[:14] + "..."
            
        self.text_item = QGraphicsSimpleTextItem(label_text, self)
        self.text_item.setBrush(QBrush(QColor("#FFFFFF")))
        # Center text label horizontally
        font_metrics = self.text_item.font()
        # approx offset based on char count
        self.text_item.setPos(-len(label_text)*3.2, 35)
        
        self.setPos(x, y)
        self.dragged = False

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.dragged = True
            # Force lines connecting to this node to update position
            for link in self.links:
                link.update_position()
        return super().itemChange(change, value)

    def mousePressEvent(self, event):
        self.dragged = False
        super().mousePressEvent(event)

    def show_details(self):
        scene = self.scene()
        if scene and hasattr(scene, "parent_page"):
            page = scene.parent_page
            dialog = DeviceDetailDialog(self.device, page.db, page)
            if dialog.exec() == QDialog.Accepted:
                page.load_topology()

    def mouseDoubleClickEvent(self, event):
        self.show_details()
        super().mouseDoubleClickEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if not self.dragged:
            self.show_details()
        else:
            scene = self.scene()
            if scene and hasattr(scene, "parent_page"):
                scene.parent_page.db.update_device_layout(self.device_id, self.pos().x(), self.pos().y())
                logger.debug(f"Saved layout pos for device {self.device_id}: {self.pos().x()}, {self.pos().y()}")

class TopologyMapPage(QWidget):
    def __init__(self, db_manager, main_window):
        super().__init__(main_window)
        self.db = db_manager
        self.main_win = main_window
        
        self.setup_ui()
        self.load_topology()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)
        
        # --- TITLE BLOCK ---
        header_layout = QHBoxLayout()
        title_widget = QWidget(self)
        title_layout = QVBoxLayout(title_widget)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(2)
        
        self.title_lbl = QLabel("Network Topology Map", title_widget)
        self.title_lbl.setObjectName("titleLabel")
        
        self.subtitle_lbl = QLabel("Logical visual representation of active network assets. Drag nodes to reorganize layout.", title_widget)
        self.subtitle_lbl.setObjectName("subtitleLabel")
        
        title_layout.addWidget(self.title_lbl)
        title_layout.addWidget(self.subtitle_lbl)
        header_layout.addWidget(title_widget)
        
        header_layout.addStretch()
        
        # Header buttons
        self.refresh_btn = QPushButton("🔄 Reset Layout", self)
        self.refresh_btn.clicked.connect(self.reset_layout)
        header_layout.addWidget(self.refresh_btn)
        
        self.upload_bg_btn = QPushButton("🗺️ Load Floor Plan", self)
        self.upload_bg_btn.clicked.connect(self.load_floor_plan)
        header_layout.addWidget(self.upload_bg_btn)
        
        self.export_btn = QPushButton("📸 Export Diagram", self)
        self.export_btn.clicked.connect(self.export_map)
        header_layout.addWidget(self.export_btn)
        
        layout.addLayout(header_layout)
        
        # --- CANVAS CARD ---
        canvas_card = QFrame(self)
        canvas_card.setObjectName("cardFrame")
        cc_layout = QVBoxLayout(canvas_card)
        cc_layout.setContentsMargins(5, 5, 5, 5)
        
        # Graphics Scene & View
        self.scene = QGraphicsScene(canvas_card)
        self.scene.parent_page = self  # reference page
        self.scene.setSceneRect(0, 0, 850, 550)
        
        self.view = QGraphicsView(self.scene, canvas_card)
        self.view.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.view.setStyleSheet("background-color: #1A1A1A; border: none; border-radius: 6px;")
        
        cc_layout.addWidget(self.view)
        layout.addWidget(canvas_card)
        
        # Legend footer
        legend_layout = QHBoxLayout()
        legend_layout.addWidget(QLabel("🟢 Online Device", self))
        legend_layout.addWidget(QLabel("🔴 Offline Device", self))
        legend_layout.addWidget(QLabel("🔵 Connecting Links (Logical Gateway Hubs)", self))
        legend_layout.addStretch()
        legend_layout.addWidget(QLabel("💡 Double-click any node to audit details", self))
        
        layout.addLayout(legend_layout)

    def load_topology(self):
        self.scene.clear()
        
        # Load background blueprint if set in config
        if hasattr(self.main_win, "config"):
            bg_img = self.main_win.config.get("floor_plan_image")
            if bg_img and os.path.exists(bg_img):
                pix = QPixmap(bg_img)
                self.scene.setBackgroundBrush(QBrush(pix.scaled(
                    self.scene.sceneRect().size().toSize(),
                    Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
                )))
            else:
                self.scene.setBackgroundBrush(QBrush(QColor("#1A1A1A")))
        else:
            self.scene.setBackgroundBrush(QBrush(QColor("#1A1A1A")))
            
        try:
            devices = self.db.get_devices()
            if not devices:
                self.scene.addSimpleText("No discovered devices to map. Run a Network Discovery scan first.", QColor("#FFFFFF"))
                return
                
            # Identify gateway router node
            gateway = None
            clients = []
            
            for d in devices:
                # Basic check: IP ends with .1 or device type is Router
                ip_parts = d["IP"].split(".")
                if d["Type"] == "Router" or (len(ip_parts) == 4 and ip_parts[3] in ("1", "254")):
                    gateway = d
                else:
                    clients.append(d)
                    
            # Fallback if no gateway found: use the first device or create a mock router
            if not gateway:
                if clients:
                    # Pop first as router to avoid empty gateway
                    gateway = clients.pop(0)
                else:
                    # Virtual placeholder
                    gateway = {
                        "DeviceID": "VIRTUAL_GATEWAY",
                        "IP": "192.168.1.1",
                        "Hostname": "Router Gateway",
                        "Status": "Online",
                        "Type": "Router",
                        "OS": "Embedded OS"
                    }
                    
            # Draw Gateway Node
            gw_x = gateway.get("LayoutX") if gateway.get("LayoutX") is not None else 425
            gw_y = gateway.get("LayoutY") if gateway.get("LayoutY") is not None else 100
            
            gw_node = DeviceNodeItem(gateway, gw_x, gw_y)
            self.scene.addItem(gw_node)
            
            # Save position if not previously recorded
            if gateway.get("LayoutX") is None:
                self.db.update_device_layout(gateway["DeviceID"], gw_x, gw_y)
            
            # Place client nodes
            if not clients:
                return
                
            radius = 200
            center_x = 425
            center_y = 330
            num_clients = len(clients)
            
            for idx, client in enumerate(clients):
                if client.get("LayoutX") is not None and client.get("LayoutY") is not None:
                    cx = client["LayoutX"]
                    cy = client["LayoutY"]
                else:
                    # Calculate circular node angles
                    angle = (2.0 * math.pi * idx) / num_clients
                    cx = center_x + radius * math.cos(angle)
                    cy = center_y + radius * math.sin(angle)
                    self.db.update_device_layout(client["DeviceID"], cx, cy)
                
                # Add node
                client_node = DeviceNodeItem(client, cx, cy)
                self.scene.addItem(client_node)
                
                # Add linking line connecting client to gateway router
                link = LinkItem(gw_node, client_node)
                self.scene.addItem(link)
                
            logger.info("Topology map laid out successfully.")
        except Exception as e:
            logger.error(f"Error loading topology map nodes: {e}")

    @Slot()
    def reset_layout(self):
        try:
            self.db.clear_device_layouts()
            logger.info("Cleared custom topology layouts.")
            self.load_topology()
        except Exception as e:
            logger.error(f"Failed to reset layout coordinates: {e}")

    @Slot()
    def load_floor_plan(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Floor Plan Blueprint Image", "", "Images (*.png *.jpg *.jpeg *.bmp)"
        )
        if file_path:
            try:
                pix = QPixmap(file_path)
                self.scene.setBackgroundBrush(QBrush(pix.scaled(
                    self.scene.sceneRect().size().toSize(),
                    Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
                )))
                
                if hasattr(self.main_win, "config"):
                    self.main_win.config.set("floor_plan_image", file_path)
                    logger.info(f"Saved floor plan background path to settings: {file_path}")
            except Exception as e:
                logger.error(f"Failed to load background image: {e}")

    @Slot()
    def export_map(self):
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Export Topology Diagram Map", "netwatch_topology.png", "PNG Image (*.png)"
        )
        if save_path:
            try:
                pixmap = QPixmap(self.scene.sceneRect().size().toSize())
                pixmap.fill(QColor("#1A1A1A"))
                painter = QPainter(pixmap)
                self.scene.render(painter)
                painter.end()
                pixmap.save(save_path)
                QMessageBox.information(self, "Export Successful", f"Topology diagram successfully saved to:\n{save_path}")
                logger.info(f"Exported topology map image to {save_path}")
            except Exception as e:
                logger.error(f"Failed to export diagram: {e}")
                QMessageBox.critical(self, "Export Error", f"Failed to export map: {e}")

    def showEvent(self, event):
        self.load_topology()
        super().showEvent(event)
